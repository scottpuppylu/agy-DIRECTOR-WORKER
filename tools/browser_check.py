#!/usr/bin/env python3
"""browser_check.py - behaviour checks for templates/choice_page.html in headless Chrome (DW 2.2.0, F04 F05 F07 page side).

Usage: python -I -X utf8 tools/browser_check.py [--chrome PATH] [--page PATH]
Browser lookup: --chrome, env DW_CHROME, google-chrome / chromium / chrome on PATH, Windows Chrome and Edge install paths.
No browser found: prints "SKIP browser_check: NOT_CHECKED <reason>" and exits 3 (6.0.0, KI-411: not a pass); with env DW_REQUIRE_BROWSER=1 it exits 1 instead (CI).
Prints one line per check "name=True/False" and the browser version at the end; exit 1 if any check fails.
Uses a fake Artifact SDK, no network, no real data. Standard library only (Python 3.9+).

6.0.0 (KI-477): what the user can see on a page, listed by the program, and what a new version of it lost:

  browser_check.py --list URL_OR_FILE --out old.json [--width 1280 --width 390] [--open CSS ...]
  browser_check.py --list URL_OR_FILE --out new.json --against old.json        (or --list new.json --against old.json)

--list opens the page (no sign-in, nothing is sent) and lists headings, pictures, buttons, links, fields and windows at each width; --open first
presses that thing and lists again, for what is inside a window. Each view is listed twice: what differs between the two (a clock, a rotating
picture) is marked and never compared. --against prints `~ WARN PAGE_LOST k1a2b3c4d [390] ...` for what is gone, there but not seen (hidden,
covered, off the page, a picture that did not load) or another picture; more is only a NOTE. A number that changed in a text is no loss. Once the
Director writes `看過 k1a2b3c4d <reason>` in DIRECTOR_LOG.md, REQUESTS.md or DECISION_REGISTER.md it is not listed again (--director DIR when it is
not found from here). A reminder: exit 0 also when something is gone; 3 when a page or a view was not seen (never "nothing is gone").
Not seen: another picture under the same name and size, what a canvas shows, a page behind a sign-in: look at these yourself.

Ideas: OpenSpec src/core/specs-apply.ts @ 4f1cfc7b (MIT, Copyright (c) 2025 FISSION AI INC), what the new version no longer holds is named first;
Playwright aria snapshots (documentation, Apache-2.0), compare what is there and not the pixels; BackstopJS `expect` @ a11d3657 (MIT), the number
counts too. The program is our own."""
import argparse
import base64
import collections
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent

STUB = """
window.fixture = {callbacks: {}, writes: [], failNext: 0, emit(name, docs) {
  this.callbacks[name]({docs: docs.map(({id, ...f}) => ({id, exists: true, data: () => f}))});
}};
window.claude = {async use(name) {
  if (name === "db") return {
    collection(name) {return {
      onSnapshot(cb) {fixture.callbacks[name] = cb},
      async add(value) {fixture.writes.push([name, value]); if (fixture.failNext > 0) {fixture.failNext--; throw new Error("net")}}
    }},
    doc() {return {onSnapshot() {}}}
  };
  if (name === "user") return {can() {return true}};
  return null;
}};
"""
PROBE = """
setTimeout(async () => {
  const R = {};
  const tick = async () => {for (let i = 0; i < 6; i++) await Promise.resolve(); await new Promise(r => setTimeout(r, 20));};
  try {
    const emit = (n, d) => fixture.emit(n, d);
    const H = "sha256:good";
    const q = {id: "CH-01", revision: 1, status: "open", snapshotHash: H};
    const rev = (hash) => ({id: "rev", questionId: "CH-01", revision: 1, title: "T", snapshotHash: hash,
      options: [{key: "A", label: "Alpha", desc: "da"}, {key: "B", label: "Beta", desc: "db"}]});
    const rep = (id, sub, choice, hash, at, extra) => ({id, kind: "choice", questionId: "CH-01", revision: 1, choice,
      submissionId: sub, snapshotHash: hash, clientAt: at, selectedOptionSnapshot: {key: choice, label: choice === "A" ? "Alpha" : "Beta"}, ...(extra || {})});
    emit("decisions", [q]); emit("choiceRevisions", [rev(H)]); await tick();
    // F04a wrong-hash reply keeps the question open
    emit("choiceReplies", [rep("R0", "s0", "B", "sha256:wrong", "2026-11-08T00:00:00Z")]); await tick();
    R.invalid_reply_keeps_open = !!document.querySelector("#open article") && !document.querySelector("#answered article")
      && document.querySelector("#open article").textContent.includes("指紋");
    // F04a' legacy reply (no hash / no submissionId) is not a valid answer
    emit("choiceReplies", [{id: "L1", kind: "choice", questionId: "CH-01", revision: 1, choice: "B", snapshotHash: H, clientAt: "2026-11-08T00:00:00Z"}]); await tick();
    R.legacy_reply_not_valid = !!document.querySelector("#open article") && !document.querySelector("#answered article")
      && document.querySelector("#open article").textContent.includes("舊格式");
    // F04b receipt only for the adopted submission
    emit("choiceReplies", [rep("R1", "first", "B", H, "2026-11-08T00:00:00Z"), rep("R2", "second", "A", H, "2026-11-08T00:00:01Z")]);
    emit("choiceReceipts", [{questionId: "CH-01", revision: 1, submissionId: "second", stage: "handed", at: "2026-11-08T00:00:02Z", wo: "WO-019"}]); await tick();
    let text = document.querySelector("#answered article").textContent;
    R.receipt_goes_to_adopted = text.includes("Alpha") && text.includes("WO-019") && !text.includes("Beta");
    // receipt that matches no valid reply is history only
    emit("choiceReplies", [rep("R1", "first", "B", H, "2026-11-08T00:00:00Z")]);
    emit("choiceReceipts", [{questionId: "CH-01", revision: 1, submissionId: "ghost", stage: "handed", at: "2026-11-08T00:00:02Z", wo: "WO-777"}]); await tick();
    text = document.querySelector("#answered article").textContent;
    R.unmatched_receipt_not_shown_as_done = !text.includes("WO-777") && text.includes("等總監讀取") && text.includes("只當歷史");
    // F05 revision doc hash differs from registered: no options, send blocked
    emit("choiceReplies", []); emit("choiceReceipts", []); emit("choiceRevisions", [rev("sha256:other")]); await tick();
    R.mismatch_blocks = !document.querySelector('#open [data-opt="B"]') && document.querySelector("#open .send").disabled
      && document.querySelector("#open article").textContent.includes("對不上");
    // F05 good hash: send, option snapshot rebuilt from registered snapshot, ids present
    emit("choiceRevisions", [rev(H)]); await tick();
    document.querySelector('#open [data-opt="B"]').click();
    document.querySelector("#open .send").click(); await tick();
    const w = fixture.writes.filter(x => x[0] === "choiceReplies").map(x => x[1]);
    R.good_send = w.length === 1 && w[0].snapshotHash === H && w[0].choice === "B" && w[0].revision === 1
      && w[0].selectedOptionSnapshot.label === "Beta" && w[0].selectedOptionSnapshot.desc === "db"
      && !!w[0].submissionId && !!w[0].pageSource && w[0].kind === "choice";
    // retry after failure keeps the submissionId only while content is the same (second question CH-02)
    const q2 = {id: "CH-02", revision: 1, status: "open", snapshotHash: "sha256:g2"};
    const rev2 = {id: "rev2", questionId: "CH-02", revision: 1, title: "T2", snapshotHash: "sha256:g2",
      options: [{key: "A", label: "Alpha"}, {key: "B", label: "Beta"}]};
    emit("decisions", [q, q2]); emit("choiceRevisions", [rev(H), rev2]); await tick();
    fixture.writes.length = 0; fixture.failNext = 2;
    const c2 = () => document.querySelector('#open article[data-id="CH-02"]');
    c2().querySelector('[data-opt="B"]').click(); c2().querySelector(".send").click(); await tick();
    c2().querySelector(".send").click(); await tick();
    c2().querySelector('[data-opt="A"]').click(); c2().querySelector(".send").click(); await tick();
    const ids = fixture.writes.map(x => x[1].submissionId + ":" + x[1].choice);
    R.retry_same_id_changed_content_new_id = ids.length === 3 && ids[0].split(":")[0] === ids[1].split(":")[0]
      && ids[2].split(":")[0] !== ids[0].split(":")[0];
    // F07 note retry: same text -> same submissionId, carries pageSource
    fixture.writes.length = 0; fixture.failNext = 1;
    document.getElementById("note-text").value = "hello"; document.getElementById("note-send").click(); await tick();
    document.getElementById("note-send").click(); await tick();
    const n = fixture.writes.filter(x => x[0] === "notes").map(x => x[1]);
    R.note_retry_same_id = n.length === 2 && n[0].submissionId === n[1].submissionId && !!n[0].pageSource && n[0].kind === "note";
    // 2.2 follow-up: nohash keeps the answered state; another revision's reply is prior, not legacy; a blocked card does not say "choose again"
    const q3 = {id: "CH-03", revision: 1, status: "open"};
    const rev3 = {id: "rev3", questionId: "CH-03", revision: 1, title: "T3", snapshotHash: "sha256:g3", options: [{key: "A", label: "Alpha"}]};
    const q4 = {id: "CH-04", revision: 2, status: "open", snapshotHash: "sha256:g4"};
    const rev4 = {id: "rev4", questionId: "CH-04", revision: 2, title: "T4", snapshotHash: "sha256:other4", options: [{key: "A", label: "Alpha"}]};
    emit("decisions", [q, q2, q3, q4]); emit("choiceRevisions", [rev(H), rev2, rev3, rev4]);
    emit("choiceReplies", [
      {id: "N1", kind: "choice", questionId: "CH-03", revision: 1, choice: "A", submissionId: "n1", clientAt: "2026-11-08T00:00:00Z", selectedOptionSnapshot: {key: "A", label: "Alpha"}},
      {id: "P1", kind: "choice", questionId: "CH-04", revision: 1, choice: "A", submissionId: "p1", snapshotHash: "sha256:old", clientAt: "2026-11-08T00:00:00Z", selectedOptionSnapshot: {key: "A", label: "Alpha"}},
      {id: "B1", kind: "choice", questionId: "CH-04", revision: 2, choice: "A", submissionId: "b1", snapshotHash: "sha256:bad", clientAt: "2026-11-08T00:00:01Z"}]);
    emit("choiceReceipts", [{questionId: "CH-03", revision: 1, submissionId: "n1", stage: "handed", at: "2026-11-08T00:00:02Z", wo: "WO-030"}]); await tick();
    const ans3 = [...document.querySelectorAll("#answered article")].map(a => a.textContent).find(x => x.includes("WO-030")) || "";
    R.nohash_keeps_answered = ans3.includes("重新登記") && !document.querySelector('#open article[data-id="CH-03"]');
    const open4 = (document.querySelector('#open article[data-id="CH-04"]') || {textContent: ""}).textContent;
    R.other_revision_is_prior_not_legacy = open4.includes("第 1 版選過") && !open4.includes("舊格式");
    R.blocked_card_does_not_say_choose_again = open4.includes("對不上") && !open4.includes("請再選一次") && !open4.includes("請照現在的選項");
  } catch (e) { R.error = String(e && e.stack || e); }
  const m = document.createElement("pre"); m.id = "w3-result"; m.textContent = JSON.stringify(R); document.body.append(m);
}, 100);
"""


def find_chrome(explicit):
    if explicit:
        return explicit if pathlib.Path(explicit).is_file() else None
    env = os.environ.get("DW_CHROME")
    if env and pathlib.Path(env).is_file():
        return env
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"):
        found = shutil.which(name)
        if found:
            return found
    bases = [os.environ.get(k) for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    for base in filter(None, bases):
        for rel in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
            candidate = pathlib.Path(base) / rel
            if candidate.is_file():
                return str(candidate)
    return None


LIST = r"""(() => {
  const text = e => (e.innerText || e.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 80);
  const name = e => (e.getAttribute('aria-label') || text(e) || e.getAttribute('alt') || e.getAttribute('title') || e.getAttribute('placeholder') || e.value || e.name || e.id || '').toString().replace(/\s+/g, ' ').trim().slice(0, 80);
  const seen = e => {
    if (e.checkVisibility && !e.checkVisibility({opacityProperty: true, visibilityProperty: true})) return 'hidden';
    const b = e.getBoundingClientRect();
    if (b.width < 2 || b.height < 2) return 'no size';
    if (b.right <= 0 || b.left >= document.documentElement.clientWidth || b.bottom + scrollY <= 0) return 'off the page';
    e.scrollIntoView({block: 'center', inline: 'nearest', behavior: 'instant'});
    const r = e.getBoundingClientRect(), pts = [[.5, .5], [.15, .5], [.85, .5]];
    const hit = pts.some(([x, y]) => {const t = document.elementFromPoint(r.left + r.width * x, r.top + r.height * y);
      return !t || t === e || e.contains(t) || t.contains(e)});
    return hit ? '' : 'covered';
  };
  const out = [], add = (kind, e, label, more) => out.push({kind, name: label, why: seen(e), ...(more || {})});
  document.querySelectorAll('h1,h2,h3,h4,h5,h6,[role=heading]').forEach(e => add('標題', e, name(e)));
  document.querySelectorAll('img,video,canvas').forEach(e => {
    const src = (e.currentSrc || e.src || '').replace(/^data:([^,]{0,30}),.*/, 'data:$1').split(/[?#]/)[0].split('/').slice(-1)[0];
    const row = {src, size: e.naturalWidth ? e.naturalWidth + 'x' + e.naturalHeight : ''};
    add('圖片', e, e.getAttribute('alt') || src || e.id || e.tagName.toLowerCase(), row);
    if (e.tagName === 'IMG' && e.complete && !e.naturalWidth) out[out.length - 1].why = 'not loaded';
  });
  document.querySelectorAll('*').forEach(e => {const m = /url\("?([^")]+)"?\)/.exec(getComputedStyle(e).backgroundImage || '');
    if (m && !m[1].startsWith('data:')) add('背景圖', e, m[1].split(/[?#]/)[0].split('/').slice(-1)[0], {})});
  document.querySelectorAll('button,[role=button],input[type=submit],input[type=button],summary').forEach(e => add('按鈕', e, name(e)));
  document.querySelectorAll('a[href]').forEach(e => add('連結', e, name(e)));
  document.querySelectorAll('input:not([type=submit]):not([type=button]):not([type=hidden]),select,textarea').forEach(e => add('輸入欄', e, (e.labels && e.labels[0] && text(e.labels[0])) || name(e)));
  document.querySelectorAll('dialog,[role=dialog],[role=alertdialog],[popover],[aria-modal=true]').forEach(e => add('彈出視窗', e, e.getAttribute('aria-label') || e.id || text(e)));
  scrollTo(0, 0);
  return JSON.stringify(out);
})()"""


def read_port(port, seconds, alive):
    """The number the browser wrote into DevToolsActivePort, or None. Not there yet and not readable yet (it is being written) are both
    waited for, up to the time given or until the browser is gone."""
    end = time.monotonic() + seconds
    while True:
        try:
            said = port.read_text().split()
            if said:
                return int(said[0])
        except (FileNotFoundError, PermissionError):
            pass
        if time.monotonic() > end or not alive():
            return None
        time.sleep(0.1)


class Page:
    """One tab of a headless browser over its own debugging port (127.0.0.1 only)."""

    def __init__(self, chrome, folder):
        flags = ["--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-background-networking", "--disable-extensions",
                 "--remote-debugging-port=0", f"--user-data-dir={folder}", "about:blank"]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            flags.insert(0, "--no-sandbox")
        self.run = subprocess.Popen([chrome, *flags], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        number = read_port(pathlib.Path(folder, "DevToolsActivePort"), 30, lambda: self.run.poll() is None)
        if number is None:
            self.close()
            raise OSError("瀏覽器沒有起來")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        tabs = json.load(opener.open(f"http://127.0.0.1:{number}/json/list", timeout=10))
        where = next(t for t in tabs if t["type"] == "page")["webSocketDebuggerUrl"]
        self.sock, self.count, self.left = socket.create_connection(("127.0.0.1", number), timeout=60), 0, b""
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((f"GET {where.split(str(number), 1)[1]} HTTP/1.1\r\nHost: 127.0.0.1:{number}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                           f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        while b"\r\n\r\n" not in self.left:
            self.left += self.more()
        head, self.left = self.left.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n")[0]:
            raise OSError("瀏覽器不接受連線")

    def more(self):
        data = self.sock.recv(65536)
        if not data:
            raise OSError("瀏覽器斷線")
        return data

    def take(self, size):
        while len(self.left) < size:
            self.left += self.more()
        data, self.left = self.left[:size], self.left[size:]
        return data

    def message(self):
        whole = b""
        while True:
            first, second = self.take(2)
            size = second & 127
            size = int.from_bytes(self.take(2 if size == 126 else 8), "big") if size > 125 else size
            data = self.take(size)
            if first & 15 in (0, 1):
                whole += data
                if first & 128:
                    return json.loads(whole)
            elif first & 15 == 8:
                raise OSError("瀏覽器斷線")

    def ask(self, method, **params):
        self.count += 1
        data, mask = json.dumps({"id": self.count, "method": method, "params": params}).encode(), os.urandom(4)
        size = len(data)
        head = bytes([129, 128 | (size if size < 126 else 126 if size < 65536 else 127)]) + (b"" if size < 126 else size.to_bytes(2 if size < 65536 else 8, "big"))
        self.sock.sendall(head + mask + bytes(b ^ mask[i & 3] for i, b in enumerate(data)))
        while True:
            got = self.message()
            if got.get("id") == self.count:
                if "error" in got:
                    raise OSError(got["error"].get("message", "?"))
                return got["result"]

    def js(self, code):
        got = self.ask("Runtime.evaluate", expression=code, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in got:
            raise OSError("頁面裡的程式出錯：" + str(got["exceptionDetails"].get("exception", {}).get("description", "?"))[:200])
        return got["result"].get("value")

    def close(self):
        self.run.terminate()
        try:
            self.run.wait(10)
        except subprocess.TimeoutExpired:
            self.run.kill()
            self.run.wait(10)


# 6.0.0 (KI-493): what the page has asked for and not got yet (fetch, its body, XMLHttpRequest); one older than 5 seconds is a line kept open, not an answer to wait for
ASKED = """(() => {
  const open = new Map(); let n = 0;
  const start = () => {open.set(++n, performance.now()); return n};
  window.__dwAsked = () => [...open.values()].filter(t => performance.now() - t < 5000).length;
  const wrap = (on, name) => {const real = on[name]; if (real) on[name] = function (...a) {const k = start(); return real.apply(this, a).finally(() => open.delete(k))}};
  wrap(window, 'fetch');
  for (const name of ['json', 'text', 'blob', 'arrayBuffer', 'formData']) wrap(Response.prototype, name);
  const send = XMLHttpRequest.prototype.send;
  XMLHttpRequest.prototype.send = function (...a) {const k = start(); this.addEventListener('loadend', () => open.delete(k), {once: true}); return send.apply(this, a)};
})()"""


def settle(page, seconds):
    """Wait until the page has loaded, what it asked for is there, and its text and size stay the same for half a second."""
    end, last, same = time.monotonic() + seconds, None, 0
    while time.monotonic() < end:
        now = page.js("[document.readyState, document.querySelectorAll('*').length, (document.body||{}).innerText?.length, [...document.images].filter(i => !i.complete && i.loading !== 'lazy').length + (window.__dwAsked ? __dwAsked() : 0)].join()")
        same = same + 1 if now == last and now.startswith("complete") and now.endswith(",0") else 0
        if same >= 4:
            return True
        last = now
        time.sleep(0.12)
    return False


def list_once(chrome, url, widths, opens, seconds=30):
    """{"url", "views": {"1280": [items], "1280 開 #menu": [items]}, "notes"}"""
    out, notes = {}, []
    folder = tempfile.mkdtemp(prefix="dw_page_")
    try:
        page = Page(chrome, folder)
        try:
            page.ask("Page.enable")
            page.ask("Page.addScriptToEvaluateOnNewDocument", source=ASKED)
            for width in widths:
                page.ask("Emulation.setDeviceMetricsOverride", width=width, height=900, deviceScaleFactor=1, mobile=width < 600)
                for one in [None, *opens]:
                    got = page.ask("Page.navigate", url=url)
                    if got.get("errorText"):
                        raise OSError(f"打不開 {url}：{got['errorText']}")
                    if not settle(page, seconds):
                        notes.append(f"{width}：{seconds} 秒後還在變，列到的可能不完整")
                    page.js("(async () => {const s = document.scrollingElement; for (let y = 0; y < Math.min(s.scrollHeight, 40000); y += 800) {scrollTo(0, y); await new Promise(r => setTimeout(r, 40))} scrollTo(0, 0)})()")
                    if one:
                        hit = page.js(f"(() => {{const e = document.querySelector({json.dumps(one)}); if (!e) return false; e.click(); return true}})()")
                        if not hit:
                            notes.append(f"{width}：找不到要打開的 {one}")
                            out[f"{width} 開 {one}"] = None
                            continue
                    settle(page, seconds)
                    got = json.loads(page.js(LIST))
                    out[f"{width} 開 {one}" if one else str(width)] = got
        finally:
            page.close()
    finally:
        shutil.rmtree(folder, ignore_errors=True)  # the browser may hold a file a moment longer
    return {"schema": "dw-page-items/1", "url": url, "views": out, "notes": notes}


def label_of(item):
    return f"{item['kind']}「{item['name'] or '沒有名字'}」"


def list_page(chrome, url, widths, opens, seconds=30):
    """list_once() twice: what the two do not have in common is marked "moves", the same version shows it differently each time. A picture that is
    there both times under one name and only its address or size differs (blob: gets a new one at each visit) stays: only these two are left out."""
    first, second = (list_once(chrome, url, widths, opens, seconds) for _ in range(2))
    whole = lambda i: json.dumps([i["kind"], i["name"], bool(i["why"]), i.get("src"), i.get("size")])  # noqa: E731
    name = lambda i: json.dumps([i["kind"], i["name"], bool(i["why"])])  # noqa: E731
    for view, items in first["views"].items():
        other = second["views"].get(view)
        if items is None or other is None:
            first["views"][view] = None
            continue
        left, rest = list(other), list(items)
        for facts in (whole, name):
            mine, count = [], collections.Counter(map(facts, left))
            for item in rest:
                if count[facts(item)] > 0:
                    count[facts(item)] -= 1
                    left.remove(next(i for i in left if facts(i) == facts(item)))
                    if facts is name:
                        item.update(src=None, size=None)
                else:
                    mine.append(item)
            rest = mine
        for item in rest:
            item["moves"] = True
        items += [{**item, "moves": True} for item in left]
    first["notes"] += [n for n in second["notes"] if n not in first["notes"]]
    return first


SAID = {"hidden": "被藏起來", "no size": "縮成看不到", "off the page": "跑到畫面外", "covered": "被別的東西蓋住", "not loaded": "圖沒載到"}


def compare(old, new):
    """[(view, what, thing)]: 不見了、看不到了、換掉了、多出來、沒看到. The number counts: three pictures of one name of which two are left is one lost.
    What moves by itself in either version is left out; a text in which only a number differs is the same thing."""
    out = []
    digits = lambda name: re.sub(r"\d+", "#", name)  # noqa: E731
    for view, before in old["views"].items():
        after = new["views"].get(view)
        if before is None or after is None:
            out.append((view, "沒看到", "這個畫面有一邊沒有列到，不能當成沒事"))
            continue
        moving = {(i["kind"], digits(i["name"])) for i in [*before, *after] if i.get("moves")}
        left = [i for i in after if (i["kind"], digits(i["name"])) not in moving]
        rest, facts, open_ = [], lambda i: (i["kind"], i["name"], bool(i["why"]), i.get("src"), i.get("size")), []
        for item in (i for i in before if (i["kind"], digits(i["name"])) not in moving):  # what is there as it was comes off first
            got = next((i for i in left if facts(i) == facts(item)), None)
            left.remove(got) if got else open_.append(item)
        left.sort(key=lambda i: json.dumps(i, sort_keys=True))  # which of two of a name is named does not depend on their order on the page
        for item in sorted(open_, key=lambda i: (bool(i["why"]), json.dumps(i, sort_keys=True))):
            same = [i for i in left if (i["kind"], i["name"]) == (item["kind"], item["name"])]
            if not same:
                rest.append(item)
                continue
            got = next((s for s in same if s.get("src") == item.get("src") and bool(s["why"]) == bool(item["why"])), same[0])
            left.remove(got)
            if got["why"] and not item["why"]:
                out.append((view, "看不到了", f"{label_of(item)}：{SAID.get(got['why'], got['why'])}"))
            elif item.get("src") and got.get("src") and (got["src"], got.get("size")) != (item["src"], item.get("size")):
                out.append((view, "換掉了", f"{label_of(item)}：{item.get('src')} {item.get('size')} → {got.get('src')} {got.get('size')}"))
        for item in rest:
            got = next((i for i in left if i["kind"] == item["kind"] and digits(i["name"]) == digits(item["name"]) and (item["why"] or not i["why"])), None)
            if got:
                left.remove(got)
            elif not item["why"]:  # what nobody could see before is no loss
                out.append((view, "不見了", label_of(item)))
        more = collections.Counter(label_of(i) for i in left if not i["why"])
        out += [(view, "多出來", name + (f" ×{n}" if n > 1 else "")) for name, n in more.items()]
    return out


def sibling(name):
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location(f"dw_{name}", pathlib.Path(__file__).with_name(f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def explained(director):
    """The k-numbers the Director wrote a reason behind."""
    ledger, text = sibling("request_ledger"), ""
    if director is None:
        try:
            runtime = sibling("_runtime")
            director = runtime.tool_home(pathlib.Path.cwd(), runtime.config_for(pathlib.Path.cwd(), None))
        except (OSError, ValueError):
            director = None
    for name in ("DIRECTOR_LOG.md", "REQUESTS.md", "DECISION_REGISTER.md") if director else ():
        try:
            text += pathlib.Path(director, name).read_text(encoding="utf-8-sig", errors="replace") + "\n"
        except OSError:
            continue
    return ledger.looked_keys(text), ledger.mark_of


def page_items(a):
    """--list / --against; see the text at the top."""
    try:
        old = json.loads(pathlib.Path(a.against).read_text(encoding="utf-8-sig")) if a.against else None
        listed = a.list.lower().endswith(".json") and pathlib.Path(a.list).is_file()
        if listed:
            new = json.loads(pathlib.Path(a.list).read_text(encoding="utf-8-sig"))
        else:
            chrome = find_chrome(a.chrome)
            if not chrome:
                return nothing_checked("PAGE_ITEMS", "這台電腦找不到 Chrome 或 Edge（--chrome 或 DW_CHROME 指定）")
            url = a.list if re.match(r"(?i)(?:https?|file):", a.list) else pathlib.Path(a.list).resolve().as_uri()
            views = list(old["views"]) if old else []  # the views of the old list, so that the two can be compared
            widths = a.width or list(dict.fromkeys(int(v.split()[0]) for v in views)) or [1280, 390]
            opens = a.open or list(dict.fromkeys(v.split(" 開 ", 1)[1] for v in views if " 開 " in v))
            new = list_page(chrome, url, widths, opens)
        for data in (d for d in (old, new) if d is not None):
            if data.get("schema") != "dw-page-items/1" or not isinstance(data.get("views"), dict):
                raise ValueError("不是 --list 寫出來的檔")
        if a.out and not listed:
            pathlib.Path(a.out).write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8")
        for note in new.get("notes") or []:
            print(f"~ NOTE {note}")
        if not listed:
            print("PAGE_ITEMS: LISTED " + "、".join(f"{view} {len(items or [])} 項（看得到 {sum(not i['why'] for i in items or [])}、自己會變 {sum(bool(i.get('moves')) for i in items or [])}）"
                                                    for view, items in new["views"].items()))
        if old is None:
            return 0 if all(new["views"].values()) else nothing_checked("PAGE_ITEMS", "有一個畫面沒有列到東西")
        rows = compare(old, new)
    except (OSError, StopIteration, ValueError, KeyError, TypeError, AttributeError) as error:
        return nothing_checked("PAGE_ITEMS", str(error)[:200] or type(error).__name__)
    told, mark_of = explained(a.director)
    lost = [(mark_of(old["url"].split("?")[0].rsplit("/", 1)[-1], view, what, thing), view, what, thing) for view, what, thing in rows if what not in ("多出來", "沒看到")]
    open_, more = [r for r in lost if r[0] not in told], [r for r in rows if r[1] == "多出來"]
    unseen = [r for r in rows if r[1] == "沒看到"]
    groups = {}
    for key, view, what, thing in open_:  # the same thing at every width is one line
        groups.setdefault((what, thing), []).append((key, view))
    for (what, thing), keys in groups.items():
        print(f"~ WARN PAGE_LOST {'、'.join('k' + k for k, _ in keys)} [{'、'.join(v for _, v in keys)}] {what}：{thing}")
    for view, _, thing in more[:10]:
        print(f"~ NOTE [{view}] 多出來：{thing}")
    if open_:
        print("    本來就要拿掉或改掉的，總監在 DIRECTOR_LOG.md 寫「看過 k… 一句原因＋誰說的」就不再列；其他的補回去（只提醒，不擋）")
    if unseen:
        return nothing_checked("PAGE_ITEMS", f"{'、'.join(v for v, _, _ in unseen)} 有一邊沒有列到，不能當成沒少（其他畫面少了或變了 {len(open_)}）")
    print(f"PAGE_ITEMS: {'WARN' if open_ else 'OK'} 少了或變了 {len(open_)}、說明過 {len(lost) - len(open_)}、多出來 {len(more)}")
    return 0


def nothing_checked(name, why, folder=None):
    """6.0.0 (KI-411): the last line and exit code 3 when nothing was looked at (_runtime.py): never a pass."""
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dw_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.nothing_checked(name, why, folder)


def skip(reason):
    code = nothing_checked("SKIP browser_check", reason)
    return 1 if os.environ.get("DW_REQUIRE_BROWSER") == "1" else code


def version(chrome):
    try:
        out = subprocess.run([chrome, "--version"], capture_output=True, timeout=20).stdout or b""
        text = out.decode("utf-8", "replace").strip()
        if re.search(r"\d+\.\d+\.\d+", text):
            return text
        # Windows Chrome/Edge do not print --version; the install folder has a version-named subfolder.
        dirs = [x.name for x in pathlib.Path(chrome).parent.iterdir() if re.fullmatch(r"\d+\.\d+\.\d+\.\d+", x.name)]
        return (pathlib.Path(chrome).name + " " + max(dirs, key=lambda s: [int(n) for n in s.split(".")])) if dirs else "(version not reported by this browser)"
    except Exception as exc:  # noqa: BLE001 - version is informational
        return "(version unknown: %s)" % exc


def use_work_temp():
    """2.2.5 (B9): with WORK_DIR set, temp files go to WORK_DIR/tmp (tempfile.tempdir and TMPDIR / TEMP / TMP for child
    processes). Git Bash exports TMPDIR, which Python reads before TEMP / TMP, so `export TEMP=...` alone did nothing."""
    work = os.environ.get("WORK_DIR", "").strip()
    if not work:
        return None
    folder = os.path.join(work, "tmp")
    os.makedirs(folder, exist_ok=True)
    tempfile.tempdir = folder
    for name in ("TMPDIR", "TEMP", "TMP"):
        os.environ[name] = folder
    return folder


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # before parse_args: --help has non-ASCII text (test_help_any_console_230)
    use_work_temp()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--chrome")
    ap.add_argument("--page", default=str(ROOT / "templates" / "choice_page.html"))
    ap.add_argument("--list", metavar="PAGE", help="6.0.0: list what the user can see on this page (URL, file, or a list made before)")
    ap.add_argument("--out", help="with --list: write the list here")
    ap.add_argument("--against", metavar="OLD.json", help="with --list: say what is gone since that list")
    ap.add_argument("--width", type=int, action="append", help="with --list: a width in pixels (default 1280 and 390); repeatable")
    ap.add_argument("--open", action="append", default=[], metavar="CSS", help="with --list: press this first and list again; repeatable")
    ap.add_argument("--director", help="with --against: the DIRECTOR folder with the explanations (default: found from here)")
    a = ap.parse_args()
    if a.list:
        if not (a.out or a.against):
            ap.error("--list needs --out (keep the list) or --against (compare it)")
        return page_items(a)
    if a.against or a.out:
        ap.error("--out and --against go with --list")
    chrome = find_chrome(a.chrome)
    if not chrome:
        return skip("no Chrome/Chromium/Edge found (use --chrome or DW_CHROME)")
    tpl = pathlib.Path(a.page).read_text(encoding="utf-8")
    html = tpl.replace("<script>", "<script>" + STUB + "</script>\n<script>", 1) + "\n<script>" + PROBE + "</script>"
    flags = ["--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-background-networking",
             "--host-resolver-rules=MAP * ~NOTFOUND", "--no-proxy-server", "--virtual-time-budget=6000", "--dump-dom"]
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        flags.append("--no-sandbox")
    with tempfile.TemporaryDirectory() as d:
        f = pathlib.Path(d) / "p.html"
        f.write_text(html, encoding="utf-8")
        try:
            r = subprocess.run([chrome] + flags + ["--user-data-dir=" + str(pathlib.Path(d) / "prof"), f.as_uri()],
                               capture_output=True, text=True, encoding="utf-8", timeout=120)
        except subprocess.TimeoutExpired:
            print("browser_check: Chrome timed out")
            print("browser: " + version(chrome))
            return 1
    m = re.search(r'<pre id="w3-result">([^<]+)</pre>', r.stdout)
    if not m:
        print("browser_check: no result from the page (exit %s) %s" % (r.returncode, r.stderr[-400:]))
        print("browser: " + version(chrome))
        return 1
    vals = json.loads(m.group(1).replace("&quot;", '"').replace("&amp;", "&"))
    for k, v in vals.items():
        print("%s=%s" % (k, v))
    print("browser: " + version(chrome))
    return 0 if "error" not in vals and vals and all(v is True for v in vals.values()) else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Write README.md, README.en.md and their pictures from one template (6.1.0, KI-527). The five repos of the series share it.

  python -I -X utf8 tools/readme_build.py [--repo DIR]            # only compare: exit 1 when a file is not what the template gives
  python -I -X utf8 tools/readme_build.py [--repo DIR] --write    # write them
  python -I -X utf8 tools/readme_build.py [--repo DIR] --ask-guard    # after a change of the guard: give it every command of quiz.json, in a
                                                                  # small project made for it, and write down there what it did and what it printed

Sources, all in templates/readme/ :
  repo.json      what differs between the repos; a repo's own README_REPO.json in its top folder goes over it, and its `words`
                 {picture: {key: [中文, English]}} goes over text.json: a platform changes a few words, never a drawing; its `measured` goes
                 over measured.json, and its `claims` {sentence of claims.json: [the sentence there, test, ...]} are read by readme_check.py
  page.md        the page: a line `@zh` / `@en` starts text of one language, `@@` goes back to both; `{{name}}` is a value of
                 repo.json; `![name]` is one picture (its alternative text is `alt` in text.json)
                 `page.en.md` is the English page (KI-537: a page this long is easier to write as two; readme_check.py holds them together)
  text.json      {picture: {key: [中文, English]}}
  quiz.json, measured.json and the registers in tools/ give the values of facts(): numbers and lists on the page are counted, never typed
  figures/       <picture>-wide.svg and <picture>-narrow.svg; `{{key}}` in a <text> is a text of that picture, a line break in
                 it is a new line; colours are the classes of STYLE; `{120|150}` in an attribute is 120 for Chinese and 150 for English,
                 `="{{m_push_p50}}"` is a measured number (one millisecond, one unit)
  `data-dark="1"` on the <svg>: the picture is dark for both themes
  moving         what a picture says is there at every moment, because a reader may scroll to it at any moment (KI-537). Only decoration
                 moves: a dot, a light on a bar, a frame that lights in turn. It stands in `<g class="go">`, which a reader who asks his
                 system for less movement does not get. `data-loop="12"` on the <svg> is the length of one round in seconds; inside `go`,
                 `<g data-on="2 5">` is seen from 2 s to 5 s. Anywhere else data-on is an error
A picture is made for each page that shows it, light / dark x wide / narrow (phone). GitHub picks one through <picture>. The dark narrow
source is written `prefers-color-scheme:dark` without a space on purpose: for a reader who fixed the theme of his GitHub account
its script switches on every source it reads as dark, whatever its width, and that would show the phone picture on a desktop.
Standard library only; nothing is fetched.
"""
import argparse
import datetime
import html
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

LANGS = {"zh": "README.md", "en": "README.en.md"}
PHONE = "(max-width: 600px)"
COLOURS = {  # bg, surface, ink, muted, line, soft, accent, the platforms cld cdx dsh agy, white card, always dark, always light, tints of ac cdx dsh agy cld, skin, hair
    "light": ("#f4f3ef #fbfaf7 #17191c #5f6368 #d9d7d0 #ecebe5 #c2410c #a16207 #0f766e #1d4ed8 #7e22ce "
              "#ffffff #17191c #f4f3ef #fbe3d5 #d5ebe6 #dde6fb #ebdff9 #f5e8cb #efc49f #4a3428").split(),
    "dark": ("#16181b #1e2024 #ebeae6 #a3a5a9 #3b3e44 #32353b #f0794a #e0a83f #4fb5a8 #7ba4f4 #bb8be8 "
             "#24272c #0c0d0f #ebeae6 #40261a #17352f #1d2c4d #33244a #392d12 #efc49f #4a3428").split(),
}
NAMES = "bg sf ink mu ln so ac cld cdx dsh agy wh dk lt t1 t2 t3 t4 t5 sk hr".split()
STYLE = ("text{font-family:ui-sans-serif,-apple-system,'Segoe UI','PingFang TC','Microsoft JhengHei UI','Noto Sans TC',sans-serif}"
         ".n{font-family:ui-monospace,SFMono-Regular,Consolas,'PingFang TC','Microsoft JhengHei UI',monospace}"
         ".x{font-weight:700}.w{font-weight:600}.z{fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}"
         ".go{display:none}@media (prefers-reduced-motion:no-preference){.go{display:inline}}")
SHADOW = {"light": ".sh{filter:drop-shadow(0 5px 12px rgba(40,30,20,.13))}", "dark": ".sh{filter:drop-shadow(0 5px 12px rgba(0,0,0,.45))}"}
MOVING = re.compile(r'\bdata-on="([\d. ]+)"')
TEXT = re.compile(r"<text\b([^>]*)>\{\{(\w+)\}\}</text>")


def style(theme, used):
    """The colours a picture uses (a class nobody names is weight for nothing), then the letters."""
    return "".join(f".{key}{{{what}:{c}}}" for n, c in zip(NAMES, COLOURS[theme]) for key, what in ((n, "fill"), ("s-" + n, "stroke")) if key in used
                   ) + STYLE + (SHADOW[theme] if "sh" in used else "")


def moving(source):
    """(source with a class for each decoration that comes and goes, the CSS that moves it)."""
    inside = []
    for tag in re.finditer(r"<g\b[^>]*?(/?)>|</g>", source):  # what is said may not come and go
        if tag.group(0) == "</g>":
            inside.pop()
        elif not tag.group(1):
            inside.append("go" in re.findall(r"[\w-]+", (re.search(r'\bclass="([^"]*)"', tag.group(0)) or [""])[0]))
            if MOVING.search(tag.group(0)) and not any(inside):
                raise ValueError(f'{tag.group(0)} is not in <g class="go">: only decoration may come and go')
    loop = re.search(r'<svg\b[^>]*?\sdata-loop="([\d.]+)"', source)
    if not loop:
        return source, ""
    whole, rules = float(loop.group(1)), {}

    def one(match):
        times = [float(t) for t in match.group(1).split()]
        return f'class="{rules.setdefault((times[0], times[1] if len(times) > 1 else whole), f"k{len(rules)}")}"'
    source = MOVING.sub(one, source.replace(loop.group(0), loop.group(0).split(" data-loop=")[0]))
    css = []
    for (start, stop), name in rules.items():
        def at(seconds):
            return f"{round(min(max(seconds, 0), whole) / whole * 100, 1):g}%"
        end = min(stop, whole - 0.4)
        css.append(f"@media (prefers-reduced-motion:no-preference){{.{name}{{animation:{name} {whole:g}s linear infinite}}}}@keyframes {name}"
                   f"{{0%,{at(start)}{{opacity:0}}{at(start + 0.4)},{at(end)}{{opacity:1}}{at(end + 0.3)},100%{{opacity:0}}}}")
    return source, "".join(css)


def told(value, lang):
    """A word of text.json: [中文, English], or one text that is not translated yet (the same in both)."""
    return value if isinstance(value, str) else value[lang == "en"]


def draw(source, words, lang, theme, counted=None):
    """One finished picture."""
    source = re.sub(r"(?<!\{)\{([^{}|]*)\|([^{}|]*)\}", lambda m: m.group(1 + (lang == "en")), source)
    source = re.sub(r'="\{\{(m_\w+)\}\}"', lambda m: f'="{counted[m.group(1)]}"', source)

    def line(match):
        attributes, value = match.group(1), words[match.group(2)]
        parts = html.escape(told(value, lang), quote=False).split("\n")
        x = re.search(r'\bx="(-?[\d.]+)"', attributes).group(1)
        step = round(float(re.search(r'font-size="([\d.]+)"', attributes).group(1)) * (1.2 if "x " in attributes else 1.5), 1)
        return f"<text{attributes}>" + parts[0] + "".join(f'<tspan x="{x}" dy="{step}">{p}</tspan>' for p in parts[1:]) + "</text>"
    done = TEXT.sub(line, re.sub(r"<!--.*?-->\s*", "", source, flags=re.S).strip().replace("\r\n", "\n"))  # what a figure is for stays in the source
    if re.search(r'<svg\b[^>]*\sdata-dark="1"', done):
        theme, done = "dark", done.replace(' data-dark="1"', "", 1)
    done, motion = moving(done)
    used = {word for names in re.findall(r'class="([^"]*)"', done) for word in names.split()}
    return re.sub(r"(<svg\b[^>]*>)", lambda m: m.group(1) + f"<style>{style(theme, used)}{motion}</style>", done, count=1) + "\n"


def picture(name, lang, alt):
    at = f"assets/readme/{name}-{lang}"
    return "\n".join([
        "<p>",
        "<picture>",
        f'  <source media="{PHONE} and (prefers-color-scheme:dark)" srcset="{at}-narrow-dark.svg">',
        f'  <source media="{PHONE}" srcset="{at}-narrow-light.svg">',
        f'  <source media="(prefers-color-scheme: dark)" srcset="{at}-wide-dark.svg">',
        f'  <img src="{at}-wide-light.svg" alt="{html.escape(alt)}" width="100%">',
        "</picture>",
        "</p>"])


def quiz_blocks(items, lang="zh"):
    """The questions of quiz.json: guess first, then open the answer. test_610_readme_quiz asks the real guard each one."""
    out = []
    for i, item in enumerate(items, 1):
        verdict = (("直接做，不打擾", "會停，先問你") if lang == "zh" else ("It just runs", "It stops and asks you"))[bool(item["stops"])]
        out.append(f"<details>\n<summary><b>{i}.</b> <code>{html.escape(item['show'], quote=False)}</code>　{told(item['about'], lang)}</summary>\n\n"
                   f"**{verdict}**{'：' if lang == 'zh' else ': '}{told(item['why'], lang)}\n\n</details>")
    return "\n".join(out)


def facts(read, source, lang="zh"):
    """{name: text} of what is counted from the repo's own files, so that a page says nothing old after a new version."""
    here, out = "templates/readme/", {}

    def data(name):
        text = read(name)
        if text is None:
            raise ValueError(f"{name} is not there: the page counts from it")
        return json.loads(text)

    def about(number):  # a number that grows with every test is told by its hundred: true until the next hundred
        return f"{number // 100 * 100:,}" if number >= 200 else str(number)
    wanted = set(re.findall(r"\{\{(\w+)\}\}", source))
    if wanted & {"n_tests"}:
        out["n_tests"] = about(len(data("tools/REGRESSIONS.json")["tests"]))
    if wanted & {"n_guards"}:
        out["n_guards"] = str(len(data("tools/guard_rules.json")["rules"]))
    if wanted & {"n_tools"}:
        out["n_tools"] = about(len(data("tools/TOOL_WHEN.json")["tools"]))
    if wanted & {"n_rules", "n_stops"}:
        kept = data("tools/RULES_REGISTRY.json")
        out.update(n_rules=about(len(kept["rules"])), n_stops=about(len(kept["stops"])))
    if wanted & {"quiz", "n_quiz", "n_quiz_stops"}:
        items = data(here + "quiz.json")["items"]
        out.update(quiz=quiz_blocks(items, lang), n_quiz=str(len(items)), n_quiz_stops=str(sum(i["stops"] for i in items)))
    if wanted & {"said_push", "said_id"}:  # the guard's own words, as --ask-guard heard them: how they begin and how they end
        out["said_push"] = data(here + "quiz.json")["said"]["git push origin main"]
        out["said_id"] = out["said_push"].partition(":")[0]
    if "said_stop" in wanted:
        out["said_stop"] = data(here + "quiz.json")["said_stop"]
    if "forms" in wanted:
        out["forms"] = told(["| 換成這種寫法 | 其實是 |", "| Written like this | What it really is |"], lang) + "\n|---|---|\n" + "\n".join(
            f"| <code>{html.escape(f['show'], quote=False).replace('|', '&#124;')}</code> | {told(f['about'], lang)} |" for f in data(here + "quiz.json")["forms"])
    if any(name.startswith("m_") for name in wanted):
        out.update({"m_" + key: str(told(value, lang) if isinstance(value, list) else value) for key, value in {**data(here + "measured.json")["values"], **json.loads(read("README_REPO.json") or "{}").get("measured", {})}.items()})
    if "toc" in wanted:
        rows, now = [], None
        for line in source.split("\n"):
            group, head = re.match(r"<!-- toc: (.+) -->$", line), re.match(r"### (\d+)\. (.+)$", line)
            if group:
                now = []
                rows.append((group.group(1), now))
            elif head and now is not None:
                now.append(f"[{head.group(1)}. {head.group(2)}](#p{head.group(1)})")
        out["toc"] = told(["| 想知道 | 從這裡看 |", "| You want to know | Look here |"], lang) + "\n|---|---|\n" + "\n".join(f"| **{name}** | {'<br>'.join(links)} |" for name, links in rows)
    return out


def page(source, values, words, lang):
    kept, now = [], None
    for line in source.replace("\r\n", "\n").split("\n"):
        if line in ("@zh", "@en", "@@"):
            now = None if line == "@@" else line[1:]
        elif now in (None, lang):
            kept.append(line)
    kept = [line for line in kept if not re.match(r"<!-- .* -->$", line)]  # notes for who writes the page
    text = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)] if isinstance(values[m.group(1)], str)
                  else values[m.group(1)][lang == "en"], "\n".join(kept))
    text = re.sub(r"(?m)^!\[(\w+)\]$", lambda m: picture(m.group(1), lang, told(words[m.group(1)]["alt"], lang)), text)
    text = re.sub(r"(?m)(?<=\S) $", "", text)  # a line that ended with words the base leaves empty
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def filled(words, counted):
    """text.json with the counted numbers in it: a picture may say {{n_tests}} too."""
    text = json.dumps(words, ensure_ascii=False)
    return json.loads(re.sub(r"\{\{(\w+)\}\}", lambda m: json.dumps(counted[m.group(1)], ensure_ascii=False)[1:-1], text))


def render(read, names):
    """{path: text} of everything that is made. read(path) gives the text of a file or None; names are the file names in figures/."""
    here = "templates/readme/"
    words = json.loads(read(here + "text.json"))
    own = json.loads(read("README_REPO.json") or "{}")
    values = {**json.loads(read(here + "repo.json")), **own}
    for name, changed in own.get("words", {}).items():
        if not set(changed) <= set(words[name]):  # a misspelt key would change nothing and nobody would see it
            raise ValueError(f"README_REPO.json words {name}: text.json has no {sorted(set(changed) - set(words[name]))}")
        words[name] = {**words[name], **changed}
    sources = {lang: (lang == "en" and read(here + "page.en.md") or read(here + "page.md")).replace("\r\n", "\n") for lang in LANGS}
    counted = {lang: facts(read, text + "{{m_}}" + "".join("{{" + k + "}}" for k in re.findall(r"\{\{(\w+)\}\}", json.dumps(words))), lang) for lang, text in sources.items()}
    made = {LANGS[lang]: page(text, {**values, **counted[lang]}, filled(words, counted[lang]), lang) for lang, text in sources.items()}
    for name in sorted(names):
        figure, size = name[:-len(".svg")].rsplit("-", 1)
        source = read(here + "figures/" + name)
        for lang in LANGS:
            if not re.search(rf"(?m)^!\[{figure}\]$", sources[lang]):
                continue
            for theme in COLOURS:
                made[f"assets/readme/{figure}-{lang}-{size}-{theme}.svg"] = draw(source, filled(words, counted[lang])[figure], lang, theme, counted[lang])
    return made


def of_folder(repo):
    repo = pathlib.Path(repo)

    def read(name):
        path = repo / name
        return path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n") if path.is_file() else None
    return read, render(read, [p.name for p in (repo / "templates/readme/figures").glob("*.svg")])


def small_project(root):
    """The project the page describes: an album that was never committed, two changed files, a password file, and nobody has agreed to anything."""
    def put(files):
        for name, text in files:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text + "\n", encoding="utf-8")
    put((("DIRECTOR/BRIEF.md", "x"), ("photos/a.jpg", "x"), ("notes.md", "x"), ("app.py", "1"), ("b.py", "1")))
    for args in (("init", "-q", "-b", "main"), ("config", "user.email", "readme@example.invalid"), ("config", "user.name", "readme"),
                 ("add", "app.py", "b.py", "notes.md", "photos"), ("commit", "-q", "-m", "x")):
        subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    put(((".env", "K=1"), ("album/1.jpg", "x"), ("app.py", "2"), ("b.py", "2"), ("empty/.keep", "")))


def asked(repo, quiz):
    """quiz.json with what this repo's guard really does: `stops` of each question, and `said`, what it prints for the first one."""
    tools = pathlib.Path(repo) / "tools"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "DW_"))}
    quiz = json.loads(json.dumps(quiz))
    with tempfile.TemporaryDirectory(prefix="dw_readme_", ignore_cleanup_errors=True) if sys.version_info >= (3, 10) else tempfile.TemporaryDirectory(prefix="dw_readme_") as folder:
        root = pathlib.Path(folder) / "shop"
        root.mkdir()
        small_project(root)

        def guard(tool, command):
            call = {"session_id": "s1", "cwd": str(root), "hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": {"command": command}}
            done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(tools / "hook_guard.py"), "--rules", str(tools / "guard_rules.json")],
                                  input=json.dumps(call), capture_output=True, encoding="utf-8", cwd=root, env=env)
            if done.returncode not in (0, 2) or done.returncode == 0 and done.stdout.strip():
                raise ValueError(f"{command}: the guard neither stops nor stays silent (exit {done.returncode}): {(done.stdout or done.stderr).strip()[:200]}")
            return done.returncode == 2, done.stderr.strip()
        for item in quiz["items"]:
            item["stops"] = guard("Bash", item["show"])[0]
        quiz["forms"] = [form for form in quiz["forms"] if guard(form["tool"], form["show"])[0]]  # the page lists what is stopped, nothing else
        for command in quiz["said"]:
            heard = re.match(r"(?s)(BLOCKED.*?。).*(還沒問：.*?。)", guard("Bash", command)[1])
            if not heard:
                raise ValueError(f"{command}: the guard's words have another form now; read them and change asked()")
            quiz["said"][command] = heard.group(1) + "\n……" + heard.group(2)
        quiz["said_stop"] = stopped_at_the_end(root, tools, env)
    return quiz


def stopped_at_the_end(root, tools, env):
    """What stop_gate.py prints when a file was changed and nothing was run after it, in the same small project."""
    (root / "DIRECTOR/RS.md").write_text("## TODO\n- [x] a\n", encoding="utf-8")
    config = root / "DIRECTOR/director_work.json"
    config.write_text(json.dumps({"schema_version": 1, "runtime": {"stop_gate": {"todo_file": "RS.md", "wake_file": "RS.md", "state_dir": "state"}}}), encoding="utf-8")
    at = [(datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=m)).isoformat() for m in (3, 2, 1)]
    edit = {"file_path": str(root / "app.py"), "old_string": "1", "new_string": "2"}
    talk = pathlib.Path(root).parent / "talk.jsonl"
    talk.write_text("\n".join(json.dumps(row) for row in (
        {"type": "user", "timestamp": at[0], "message": {"role": "user", "content": "x"}},
        {"type": "assistant", "timestamp": at[1], "cwd": str(root), "message": {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "Edit", "input": edit}]}},
        {"type": "user", "timestamp": at[2], "cwd": str(root), "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": "updated"}]}})) + "\n", encoding="utf-8")
    call = {"session_id": "s1", "last_assistant_message": "ok", "cwd": str(root), "transcript_path": str(talk)}
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(tools / "stop_gate.py"), "--hook", "stop", "--config", str(config)],
                          input=json.dumps(call), capture_output=True, encoding="utf-8", cwd=root, env=env)
    heard = re.search(r"(STOP_GATE: BLOCK N13: .*?。)(.*?)。?(?: \||$)", done.stdout + done.stderr, re.M)
    if done.returncode != 2 or not heard:
        raise ValueError(f"stop_gate.py does not stop a change nobody ran any more, or says it in another form: {(done.stdout + done.stderr).strip()[:300]}")
    return re.sub(r"\d\d:\d\d", "04:37", heard.group(1)) + "\n" + heard.group(2)


def quiz_text(quiz):
    """quiz.json as it is kept: one question on one line."""
    def rows(items):
        return "[\n" + ",\n".join("  " + json.dumps(i, ensure_ascii=False) for i in items) + "\n ]"
    return "{\n" + ",\n".join(f" {json.dumps(k)}: " + (rows(v) if isinstance(v, list) else json.dumps(v, ensure_ascii=False)) for k, v in quiz.items()) + "\n}\n"


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=str(pathlib.Path(__file__).resolve().parent.parent))
    ap.add_argument("--write", action="store_true", help="write the files instead of comparing them")
    ap.add_argument("--ask-guard", action="store_true", help="write into quiz.json what the guard of this repo does with each command")
    a = ap.parse_args(argv)
    try:
        if a.ask_guard:
            path = pathlib.Path(a.repo) / "templates/readme/quiz.json"
            before = json.loads(path.read_text(encoding="utf-8"))
            after = asked(a.repo, before)
            path.write_bytes(quiz_text(after).encode("utf-8"))
            print(f"README_BUILD: ASKED {len(after['items'])} commands, {len(after['forms'])} of {len(before['forms'])} other forms are stopped; "
                  + ("quiz.json changed: read the `why` of what is different, then --write" if after != before else "nothing is different"))
            return 0
        read, made = of_folder(a.repo)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, UnicodeDecodeError) as error:
        print(f"README_BUILD: INVALID {type(error).__name__}: {error}")
        return 2
    stale = [name for name, text in made.items() if read(name) != text]
    for name in stale:
        print(("WROTE " if a.write else "STALE ") + name)
        if a.write:
            path = pathlib.Path(a.repo) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(made[name].encode("utf-8"))
    ok = a.write or not stale
    print(f"README_BUILD: {'PASS' if ok else 'FAIL'} files={len(made)} {'written' if a.write else 'stale'}={len(stale)}"
          + ("" if ok else " (run it with --write)"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

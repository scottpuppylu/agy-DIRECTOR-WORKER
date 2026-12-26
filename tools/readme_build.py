#!/usr/bin/env python3
"""Write README.md, README.en.md and their pictures from one template (6.1.0, KI-527). The five repos of the series share it.

  python -I -X utf8 tools/readme_build.py [--repo DIR]            # only compare: exit 1 when a file is not what the template gives
  python -I -X utf8 tools/readme_build.py [--repo DIR] --write    # write them

Sources, all in templates/readme/ :
  repo.json      what differs between the repos; a repo's own README_REPO.json in its top folder goes over it, and its `words`
                 {picture: {key: [中文, English]}} goes over text.json: a platform changes a few words, never a drawing
  page.md        the page: a line `@zh` / `@en` starts text of one language, `@@` goes back to both; `{{name}}` is a value of
                 repo.json; `![name]` is one picture (its alternative text is `alt` in text.json)
  text.json      {picture: {key: [中文, English]}}
  figures/       <picture>-wide.svg and <picture>-narrow.svg; `{{key}}` in a <text> is a text of that picture, a line break in
                 it is a new line; colours are the classes of STYLE
A picture is made in 2 languages x light / dark x wide / narrow (phone). GitHub picks one through <picture>. The dark narrow
source is written `prefers-color-scheme:dark` without a space on purpose: for a reader who fixed the theme of his GitHub account
its script switches on every source it reads as dark, whatever its width, and that would show the phone picture on a desktop.
Standard library only; nothing is fetched.
"""
import argparse
import html
import json
import pathlib
import re
import sys

LANGS = {"zh": "README.md", "en": "README.en.md"}
PHONE = "(max-width: 600px)"
COLOURS = {  # bg, surface, ink, muted, line, soft, accent, then the platforms cld cdx dsh agy
    "light": "#f4f3ef #fbfaf7 #17191c #5f6368 #d9d7d0 #ecebe5 #c2410c #a16207 #0f766e #1d4ed8 #7e22ce".split(),
    "dark": "#16181b #1e2024 #ebeae6 #a3a5a9 #35383d #282a2f #f0794a #e0a83f #4fb5a8 #7ba4f4 #bb8be8".split(),
}
NAMES = "bg sf ink mu ln so ac cld cdx dsh agy".split()
STYLE = ("text{font-family:ui-sans-serif,-apple-system,'Segoe UI','PingFang TC','Microsoft JhengHei UI','Noto Sans TC',sans-serif}"
         ".n{font-family:ui-monospace,SFMono-Regular,Consolas,'PingFang TC','Microsoft JhengHei UI',monospace}"
         ".x{font-weight:700}.w{font-weight:600}.z{fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}"
         "@media (prefers-reduced-motion:reduce){.go{display:none}}")
TEXT = re.compile(r"<text\b([^>]*)>\{\{(\w+)\}\}</text>")


def style(theme):
    return "".join(f".{n}{{fill:{c}}}.s-{n}{{stroke:{c}}}" for n, c in zip(NAMES, COLOURS[theme])) + STYLE


def draw(source, words, lang, theme):
    """One finished picture."""
    def line(match):
        attributes, value = match.group(1), words[match.group(2)]
        parts = html.escape(value if isinstance(value, str) else value[lang == "en"], quote=False).split("\n")
        x = re.search(r'\bx="([\d.]+)"', attributes).group(1)
        step = round(float(re.search(r'font-size="([\d.]+)"', attributes).group(1)) * (1.2 if "x " in attributes else 1.5), 1)
        return f"<text{attributes}>" + parts[0] + "".join(f'<tspan x="{x}" dy="{step}">{p}</tspan>' for p in parts[1:]) + "</text>"
    done = TEXT.sub(line, re.sub(r"<!--.*?-->\s*", "", source, flags=re.S).strip().replace("\r\n", "\n"))  # what a figure is for stays in the source
    return re.sub(r"(<svg\b[^>]*>)", lambda m: m.group(1) + f"<style>{style(theme)}</style>", done, count=1) + "\n"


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


def page(source, values, words, lang):
    kept, now = [], None
    for line in source.replace("\r\n", "\n").split("\n"):
        if line in ("@zh", "@en", "@@"):
            now = None if line == "@@" else line[1:]
        elif now in (None, lang):
            kept.append(line)
    text = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)] if isinstance(values[m.group(1)], str)
                  else values[m.group(1)][lang == "en"], "\n".join(kept))
    text = re.sub(r"(?m)^!\[(\w+)\]$", lambda m: picture(m.group(1), lang, words[m.group(1)]["alt"][lang == "en"]), text)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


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
    made = {LANGS[lang]: page(read(here + "page.md"), values, words, lang) for lang in LANGS}
    for name in sorted(names):
        figure, size = name[:-len(".svg")].rsplit("-", 1)
        source = read(here + "figures/" + name)
        for lang in LANGS:
            for theme in COLOURS:
                made[f"assets/readme/{figure}-{lang}-{size}-{theme}.svg"] = draw(source, words[figure], lang, theme)
    return made


def of_folder(repo):
    repo = pathlib.Path(repo)

    def read(name):
        path = repo / name
        return path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n") if path.is_file() else None
    return read, render(read, [p.name for p in (repo / "templates/readme/figures").glob("*.svg")])


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=str(pathlib.Path(__file__).resolve().parent.parent))
    ap.add_argument("--write", action="store_true", help="write the files instead of comparing them")
    a = ap.parse_args(argv)
    try:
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

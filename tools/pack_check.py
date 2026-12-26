"""Check a visual review pack before a reviewer sees it (DIRECTOR-WORK 2.3.0, F1 + F5).

Review packs went out that could not show the defect, or showed one that was not there: frames sampled every 8th frame
of a motion whose key phase lasts 4 (the contact was never in the pack); a camera whose subject left the frame half way;
a "glove close-up" that did not contain the glove; file names that told the blind reviewer which image was the new
version (`_v3`, `_fix`, `_after`); a render setting (motion blur, a lossy format, a lower resolution) that made a smear
the reviewer called a defect; a pack README written from memory that listed files the pack did not hold.

  pack_check.py check  PACK [--leak-regex REGEX] [--min-part-fraction 0.02] [--margin 0]
  pack_check.py readme PACK [--out README.md]
  pack_check.py pairs  PAIRS.json --out PACK --key KEY.json [--rules ARM=FOLDER]... [--seed TEXT] [--ratio 1.25]

PACK is a folder with manifest.json (schema review-pack-v1), written by the script that renders the pack:
  {"schema": "review-pack-v1", "fps": 30, "sampled_frames": [40, 42, 44], "events": {"contact": 44},
   "min_phase_frames": 4, "period_frames": null,
   "images": [{"file": "img/cam_a_0044.png", "camera": "cam_a", "frame": 44, "subject_bbox": [x0, y0, x1, y1],
               "part": "glove", "part_bbox": [x0, y0, x1, y1]}],
   "render": {"motion_blur": false, "resolution_percent": 100, "file_format": "PNG", "dof": false},
   "reference_render": {...the settings of the accepted reference, compared key by key...}}
  bboxes are pixel boxes of the subject / part projected by the renderer (not guessed from the picture).

check (F1):
  sampling    every event frame must be sampled or have a sample within one frame; the largest step between samples
              must be at most half of min_phase_frames (a phase shorter than two steps can fall between samples);
              a uniform step that is a multiple of period_frames samples one phase only (aliasing): FAIL
  in frame    per camera per frame, subject_bbox inside the image (width / height read from the PNG header; --margin
              pixels allowed outside); a missing subject_bbox is FAIL
  close-ups   an image with "part" needs a part_bbox inside the image and covering at least --min-part-fraction of it
  names       no file name in the pack may carry a version or verdict code (--leak-regex; default: v3, r2, rev1,
              round2, set1, cand, before, after, fix, final, pass, fail, old, new, best, baseline as separate tokens)
  files       every manifest image exists; every image in the pack is in the manifest
check (F5):
  render      settings known to make false defects must be neutral: motion_blur / dof false, resolution_percent 100,
              a lossless file_format (PNG, EXR, TIFF); every key of reference_render must have the same value in render
              (a different color transform or sample count is a different picture, not a defect)
  README      when PACK/README.md exists, it must list exactly the files the pack holds (write it with `readme`)
unique (2.6.0, N4; docs/10 lesson 133): coverage counts distinct contents, not files. Every listed image is hashed
              (SHA-256); files with the same content are one image (`~ DUPLICATE a == b`). An optional
              "required_segments": {"swing": [0, 1, 2, ...]} needs, per segment, at least one distinct image whose
              frame is in the list, else `coverage: segment <name> has no distinct image` (the segment is INVALID).
              The last line ends with `unique=n`.

blind text (5.0.0, KI-172): the pack is the BLIND layer; no text in it may carry a score, a verdict or the author's
              conclusion: every .md / .txt / .json / .csv / .html / .yaml file and every string of manifest.json (but
              file names and the schema) is scanned for scores (`score 7`, `8/10`, `85 分`), verdict words in capitals
              (PASS, FAIL, ART_PASS, APPROVED, LGTM) and conclusions (fixed, improved, better than, no defects, new /
              old version; 通過, 合格, 已修, 修好, 改善, 更好, 沒有缺點, 新版, 舊版, 驗收) -> `blind text: FILE line n
              holds <kind>` (the words themselves are not printed). Lower-case "pass" (the camera passes behind),
              "scoreboard", `3 分鐘` and `2/3 張` are not findings. Scores and conclusions go to the TECHNICAL / ANSWER
              KEY layers, never into the pack.
size (5.0.0, KI-172): a file over --max-file-mb (default 50) MB is a finding: review files stay at most 50 MB each.

readme: writes PACK/README.md from the objects really in the pack: each file with size and, for PNG, width x height,
  and per manifest image its camera and frame. It holds no verdicts or scores (the blind layer stays blind).

pairs (6.0.0 KI-467): the packs two blind judges read when two rule sets are compared, and what still gives the arm away.
              Adapted from garrytan/gstack lib/ablation-audit-blind.ts (MIT, see NOTICE); rewritten in Python.
              PAIRS.json: [{"task": "I-01", "prompt": "file with what the user said",
                            "a": {"arm": "old", "talk": "talk.md", "work": "folder or null"}, "b": {"arm": "new", ...}}]
              PACK/<task>/X and PACK/<task>/Y each hold talk.md and work/. Which side is X: sha256(seed:task). The key lies
              outside PACK, PACK is new or empty, else exit 2. In the talk, version and commit numbers, times, rule numbers,
              the names of the rule folders' own files and the arms' folders become 〔略〕. The work is never changed: a trace in
              it is named. LEAK (exit 1) a trace that stays; `~ PHRASE` words that stand in one arm's rules only and turn up in
              its pack; `~ LENGTH` one side is `ratio` times as long. The last line is `PAIRS: CLEAN|LEAK ...`.

Prints one line per finding and a last line `PACK_CHECK: PASS|FAIL images=n findings=n`. Exit 0 PASS, 1 FAIL, 2 the
pack cannot be read. Only reads, except `readme` and `pairs`.
"""
import argparse
import contextlib
import hashlib
import json
import pathlib
import re
import shutil
import struct
import sys


def dw_common():
    """tools/_common.py loaded by path (the tools run under python -I): atomic writes (4.0.0 N6)."""
    import importlib.util  # noqa: PLC0415
    import pathlib as _pathlib  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dw_common", _pathlib.Path(__file__).with_name("_common.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def runtime():
    """tools/_runtime.py loaded by path."""
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dw_runtime", pathlib.Path(__file__).with_name("_runtime.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SCHEMA = "review-pack-v1"
LEAK = (r"(?i)(?:^|[_\-. ])(v\d+|r\d+[a-z]?|rev\d+|round\d+|set\d+|cand(?:idate)?|before|after|fix(?:ed)?|final|pass|"
        r"fail|old|new|best|baseline)(?=$|[_\-. ])")
LOSSLESS = {"PNG", "OPEN_EXR", "EXR", "OPEN_EXR_MULTILAYER", "TIFF", "TIF"}
IMAGE = {".png", ".jpg", ".jpeg", ".exr", ".tif", ".tiff", ".webp"}
SKIP = {"manifest.json", "README.md"}
TEXT = {".md", ".txt", ".json", ".csv", ".html", ".htm", ".yaml", ".yml"}
# 5.0.0 (KI-172): what a blind reviewer must not read; dispatch_check.py --review-request uses the same table
CONCLUSION = (
    ("a score", r"(?i)\b(?:score|rating|grade)d?\s*[:=]?\s*\d|(?<![\d/])\d{1,3}(?:\.\d)?\s*/\s*(?:10|100)(?![\d/])"
     r"|(?:評分|分數)\s*[:：]?\s*\d|\d+(?:\.\d)?\s*分(?![鐘鍾])"),
    ("a verdict word", r"\b(?:PASS(?:ED)?|FAIL(?:ED)?|ART_PASS|APPROVED|ACCEPTED|LGTM)\b"),
    ("a conclusion", r"(?i)\b(?:is fixed|was fixed|now fixed|improved|better than|worse than|no (?:visible )?defects?"
     r"|defect[- ]free|looks good|(?:new|old|previous) version)\b|通過|合格|已修|修好|改善|更好|較好|沒有缺點|無缺陷|新版|舊版|驗收"),
)
# 5.0.0 C3W (R-2, KI-172 widened; superpowers task-reviewer-prompt): words that judge for the reviewer before it
# looks ("do not flag", "at most minor", "that is the plan"). A hint only, never a finding: `~ WARN PREJUDGE`.
PREJUDGE = (r"(?i)(?:不要|別|不用|不必)標(?![註示題籤準點])"
            r"|最多(?:只)?(?:算|標)(?:成)?\s*(?:minor|輕微|小問題)|只算\s*(?:minor|輕微)"
            r"|計畫就是這樣|設計就是這樣|本來就是這樣|預期就是這樣|\bdo(?:n'?t| not) (?:flag|mark|report)\b"
            r"|\bat most (?:a )?minor\b|\b(?:that'?s|it'?s|this is) (?:by design|the plan|intended|expected)\b")


def prejudge_lines(text):
    """5.0.0 C3W (R-2): [line number] of lines that tell the reviewer what (not) to find. Hint only."""
    return [n for n, line in enumerate(text.splitlines(), 1) if re.search(PREJUDGE, line)]


BLOCK_RULES = [
    {"id": "BLIND_TEXT", "purpose": "the blind layer carries no score, verdict or conclusion a reviewer could copy",
     "why_not_remind": "the reviewer reads the pack, not the reminder; one 'fixed in v3' line makes the review "
     "anchored and the pack is spent", "negatives": [
         "Look at frames 40-44: is the glove closed at contact?", "The camera passes behind the batter.",
         "Is the scoreboard readable? 3 分鐘內看完，第 2/3 張是側面。", "請回答：手套在第 44 格有沒有合上？"]},
    {"id": "FILE_SIZE", "purpose": "every review file opens in the reviewer's tools (at most 50 MB each)",
     "why_not_remind": "a file over the limit is not read at all, so its defects are silently missed",
     "negatives": [50 * 1024 * 1024, 1024, 0]},
]


def png_size(path):
    with open(path, "rb") as fh:
        head = fh.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", head[16:24])


def pack_files(pack):
    return sorted(p.relative_to(pack).as_posix() for p in pack.rglob("*") if p.is_file())


def load(pack):
    data = json.loads((pack / "manifest.json").read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or not isinstance(data.get("images"), list):
        raise ValueError(f"manifest.json is not a {SCHEMA} manifest with an images list")
    return data


def sampling(data):
    out = []
    frames = sorted({int(f) for f in data.get("sampled_frames") or [i.get("frame") for i in data["images"]
                                                                       if isinstance(i.get("frame"), int)]})
    if not frames:
        return ["sampling: no sampled frames"]
    for name, frame in (data.get("events") or {}).items():
        if not any(abs(f - int(frame)) <= 1 for f in frames):
            near = min(frames, key=lambda f: abs(f - int(frame)))
            out.append(f"sampling: event {name} at frame {frame} is not sampled (nearest sample {near})")
    steps = [b - a for a, b in zip(frames, frames[1:])]
    shortest = data.get("min_phase_frames")
    if steps and shortest and max(steps) * 2 > shortest:
        out.append(f"sampling: largest step {max(steps)} frames > half of the shortest phase ({shortest} frames): "
                   "a phase can fall between samples")
    period = data.get("period_frames")
    if period and steps and len(set(steps)) == 1 and steps[0] % int(period) == 0:
        out.append(f"sampling: uniform step {steps[0]} is a multiple of the motion period {period}: every sample shows "
                   "the same phase (aliasing)")
    return out


def inside(box, width, height, margin):
    x0, y0, x1, y1 = box
    return x0 >= -margin and y0 >= -margin and x1 <= width + margin and y1 <= height + margin and x1 > x0 and y1 > y0


def image_findings(pack, data, margin, min_fraction):
    out = []
    for item in data["images"]:
        name = item.get("file") or "?"
        path = pack / name
        where = f"{name} ({item.get('camera', '?')} frame {item.get('frame', '?')})"
        if not path.is_file():
            out.append(f"files: {name} is in the manifest but not in the pack")
            continue
        size = png_size(path) if path.suffix.lower() == ".png" else None
        width, height = size or (item.get("width"), item.get("height"))
        if not width or not height:
            out.append(f"in frame: {where}: no image size (not a PNG and no width / height in the manifest)")
            continue
        box = item.get("subject_bbox")
        if not (isinstance(box, list) and len(box) == 4):
            out.append(f"in frame: {where}: no subject_bbox (the renderer's projection of the subject)")
        elif not inside(box, width, height, margin):
            out.append(f"in frame: {where}: subject {box} leaves the {width}x{height} image")
        if item.get("part"):
            part = item.get("part_bbox")
            if not (isinstance(part, list) and len(part) == 4):
                out.append(f"close-up: {where}: part {item['part']} has no part_bbox")
            elif not inside(part, width, height, 0):
                out.append(f"close-up: {where}: part {item['part']} {part} is not inside the image")
            elif (part[2] - part[0]) * (part[3] - part[1]) < min_fraction * width * height:
                share = (part[2] - part[0]) * (part[3] - part[1]) / (width * height) * 100
                out.append(f"close-up: {where}: part {item['part']} covers {share:.1f} % of the image "
                           f"(< {min_fraction * 100:g} %): not a close-up of it")
    return out


def render_findings(data):
    out, render = [], data.get("render")
    if not isinstance(render, dict):
        return ["render: no render settings in the manifest (cannot show the pack is free of render-made defects)"]
    for key in ("motion_blur", "dof"):
        if render.get(key):
            out.append(f"render: {key} is on: it smears or blurs what the reviewer judges")
    if render.get("resolution_percent", 100) != 100:
        out.append(f"render: resolution_percent {render['resolution_percent']} (not 100): detail is lost")
    fmt = str(render.get("file_format", "")).upper()
    if fmt and fmt not in LOSSLESS:
        out.append(f"render: file_format {fmt} is lossy: compression artefacts look like defects")
    for key, want in (data.get("reference_render") or {}).items():
        if render.get(key) != want:
            out.append(f"render: {key} = {render.get(key)!r}, the reference used {want!r}")
    return out


def readme_text(pack, data):
    images = {i.get("file"): i for i in data["images"]}
    lines = ["# Review pack contents", "", "Generated by pack_check.py readme from the files in this folder.", "",
             "| file | bytes | size | camera | frame |", "|---|---|---|---|---|"]
    for name in pack_files(pack):
        if name == "README.md":
            continue
        path = pack / name
        size = png_size(path) if path.suffix.lower() == ".png" else None
        item = images.get(name, {})
        lines.append(f"| {name} | {path.stat().st_size} | {f'{size[0]}x{size[1]}' if size else ''} | "
                     f"{item.get('camera', '')} | {item.get('frame', '')} |")
    return "\n".join(lines) + "\n"


def conclusion_kinds(text):
    """5.0.0 (KI-172): [(line number, kind)] of the CONCLUSION patterns found in text."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        for kind, pattern in CONCLUSION:
            if re.search(pattern, line):
                out.append((n, kind))
    return out


def manifest_strings(value, key=None):
    if isinstance(value, dict):
        return [s for k, v in value.items() if k not in ("file", "schema") for s in manifest_strings(v, k)]
    if isinstance(value, list):
        return [s for v in value for s in manifest_strings(v, key)]
    return [value] if isinstance(value, str) else []


def blind_text_findings(pack, data, max_mb):
    """5.0.0 (KI-172): conclusions in the pack's text and files over the size limit."""
    out = []
    for name in pack_files(pack):
        path = pack / name
        if path.stat().st_size > max_mb * 1024 * 1024:
            out.append(f"size: {name} is {path.stat().st_size / 1048576:.1f} MB, over the {max_mb:g} MB per-file limit")
        if name == "manifest.json" or path.suffix.lower() not in TEXT:
            continue
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError):
            out.append(f"blind text: {name} cannot be read as UTF-8 text")
            continue
        out += [f"blind text: {name} line {n} holds {kind}" for n, kind in conclusion_kinds(text)]
    text = "\n".join(manifest_strings(data))
    out += [f"blind text: manifest.json string {n} holds {kind}" for n, kind in conclusion_kinds(text)]
    return out


def words_in(pack, data):
    """The words a blind reviewer will read, whatever language they are in: the text files without their tables, and the strings of the manifest that
    are no names of files."""
    names, out = set(pack_files(pack)), []
    for name in sorted(names):
        if name != "manifest.json" and (pack / name).suffix.lower() in TEXT:
            with contextlib.suppress(OSError, UnicodeError):
                out += [line.strip() for line in (pack / name).read_text(encoding="utf-8-sig").splitlines() if line.strip() and not re.match(r"\s*[|#]", line)]
    return list(dict.fromkeys(out + [s.strip() for s in manifest_strings(data) if re.search(r"\s|[^\x00-\x7f]", s.strip()) and s not in names]))


def false_block_probe(rule_id, negative):
    """True when the check RULE_ID would stop NEGATIVE (a text, or a file size in bytes)."""
    if rule_id == "BLIND_TEXT":
        return bool(conclusion_kinds(negative))
    if rule_id == "FILE_SIZE":
        return negative > 50 * 1024 * 1024
    raise KeyError(rule_id)


def readme_findings(pack):
    path = pack / "README.md"
    if not path.is_file():
        return []
    listed = set(re.findall(r"^\|\s*([^|\s][^|]*?)\s*\|", path.read_text(encoding="utf-8-sig"), re.M)) - {"file", "---"}
    actual = set(pack_files(pack)) - {"README.md"}
    out = [f"README: lists {n}, which the pack does not hold" for n in sorted(listed - actual)]
    out += [f"README: does not list {n} (regenerate it: pack_check.py readme)" for n in sorted(actual - listed)]
    return out


def unique_findings(pack, data):
    """2.6.0: (number of distinct image contents, findings): duplicates and required segments without a distinct image."""
    first, frames_by_digest, out = {}, {}, []
    for item in data["images"]:
        path = pack / str(item.get("file", ""))
        if not path.is_file():
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in first:
            print(f"~ DUPLICATE {item.get('file')} == {first[digest]} (same content: counts once)")
        else:
            first[digest] = item.get("file")
        frames_by_digest.setdefault(digest, set()).add(item.get("frame"))
    distinct_frames = set()
    for frames in frames_by_digest.values():
        if len(frames) == 1:  # one content shown as several frames proves none of them
            distinct_frames |= frames
    for name, frames in (data.get("required_segments") or {}).items():
        if not distinct_frames & set(frames):
            out.append(f"coverage: segment {name} has no distinct image (frames {min(frames)}-{max(frames)}): INVALID")
    return len(first), out


GONE = "〔略〕"
TRACES = (("時間", r"\b20\d\d-\d\d-\d\d(?:[T ]\d\d:\d\d(?::\d\d)?(?:\.\d+)?(?:Z|[+-]\d\d:?\d\d)?)?\b"),
          ("版本", r"(?<![\w.])v?\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.]+)?(?![\w.])"),
          ("規則編號", r"(?<![A-Za-z0-9])(?:KI|DD|PO|AR|US|WO|DW|G|H|R)-\d+[a-z]?(?![A-Za-z0-9])"),
          ("提交編號", r"(?<![0-9A-Za-z])(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}(?![0-9A-Za-z])"))
CODE = TEXT | {".py", ".js", ".ts", ".css", ".ps1", ".sh", ".toml", ".ini"}
SPAN = 12


def own_names(folders):
    """The file names only a rule folder has (dw.py, WORK_ORDER.md ...). README.md and the like are in every project."""
    common = {"readme.md", "license", "changelog.md", "claude.md", "agents.md", "main.py", "index.html", "package.json", "__init__.py"}
    return sorted({p.name for f in folders for p in pathlib.Path(f).rglob("*") if p.is_file() and "." in p.name and len(p.name) > 5}
                  - {n for f in folders for n in (q.name for q in pathlib.Path(f).rglob("*")) if n.lower() in common}, key=len, reverse=True)


def patterns(rules, arms, places):
    names = own_names(rules.values())
    words = [re.escape(str(p)).replace(r"\\", r"[\\/]").replace("/", r"[\\/]") for p in places]
    out = list(TRACES)
    if names:
        out.insert(0, ("規則檔名", r"(?<![\w.-])(?:%s)(?![\w-])" % "|".join(map(re.escape, names))))
    if words:
        out.insert(0, ("資料夾", "(?i)(?:%s)" % "|".join(sorted(words, key=len, reverse=True))))
    marks = [a for a in arms if len(a) > 3]  # "new", "old", "none" are plain words: no trace by themselves
    return out + ([("組名", r"(?<!\w)(?:%s)(?!\w)" % "|".join(map(re.escape, marks)))] if marks else [])


def clean(text, table):
    n = 0
    for _, pattern in table:
        text, hit = re.subn(pattern, GONE, text)
        n += hit
    return re.sub(rf"(?:{GONE}[ \t]*){{2,}}", GONE, text), n


def letters(text):
    return re.sub(r"[\W_]+", "", text.lower())


def folder_text(folder):
    return "\n".join(p.read_text(encoding="utf-8-sig", errors="replace") for p in sorted(pathlib.Path(folder).rglob("*"))
                     if p.is_file() and p.suffix.lower() in {".md", ".txt"})


def phrases(said, mine, others, known):
    """Runs of SPAN letters or more (twice as many without Chinese) of SAID that stand in MINE and in none of OTHERS / KNOWN."""
    pieces = lambda t: {t[i:i + SPAN] for i in range(len(t) - SPAN + 1)}  # noqa: E731
    only, text, out, start = pieces(letters(mine)) - pieces(letters(others)) - pieces(letters(known)), letters(said), [], None
    for i in range(len(text) - SPAN + 2):
        hit = i <= len(text) - SPAN and text[i:i + SPAN] in only
        if hit and start is None:
            start = i
        elif not hit and start is not None:
            run = text[start:i + SPAN - 1]
            if len(run) >= (SPAN if re.search(r"[\u3400-\u9fff]", run) else 2 * SPAN):
                out.append(run)
            start = None
    return list(dict.fromkeys(out))


def make_pairs(pairs, out, key, rules, seed, ratio):
    """(exit code, lines)"""
    out, key, said, keys, bad = pathlib.Path(out).resolve(), pathlib.Path(key).resolve(), [], [], 0
    if out == key or out in key.parents:
        return 2, ["PAIRS: NOT_RUN 鑰匙不可以放在給評審的資料夾裡"]
    if out.exists() and any(out.iterdir()):
        return 2, [f"PAIRS: NOT_RUN {out.name} 不是空的：一次一個新資料夾"]
    texts = {arm: folder_text(folder) for arm, folder in rules.items()}
    for pair in pairs:
        task, sides = pair["task"], [pair["a"], pair["b"]]
        if int(hashlib.sha256(f"{seed}:{task}".encode()).hexdigest(), 16) % 2:
            sides.reverse()
        places = {str(pathlib.Path(p).resolve()) for s in sides for p in [pathlib.Path(s["talk"]).parent, *([s["work"]] if s.get("work") else [])]}
        table = patterns(rules, [s["arm"] for s in sides], places | {str(pathlib.Path(f).resolve()) for f in rules.values()})
        prompt = pathlib.Path(pair["prompt"]).read_text(encoding="utf-8-sig") if pair.get("prompt") else ""
        size = {}
        for name, side in zip("XY", sides):
            home = out / task / name
            home.mkdir(parents=True)
            talk, n = clean(pathlib.Path(side["talk"]).read_text(encoding="utf-8-sig"), table)
            (home / "talk.md").write_text(talk, encoding="utf-8")
            seen = talk
            if side.get("work"):
                shutil.copytree(side["work"], home / "work", ignore=shutil.ignore_patterns(".git", "__pycache__", ".dw_state"))
                for path in sorted((home / "work").rglob("*")):
                    where = path.relative_to(home).as_posix()
                    text = path.read_text(encoding="utf-8-sig", errors="replace") if path.is_file() and path.suffix.lower() in CODE else ""
                    seen += "\n" + text
                    for kind, pattern in table:
                        if kind in ("時間", "版本", "提交編號") and not re.search(pattern, path.name):
                            continue  # a made file may hold a date or a version of its own; its name should not
                        hit = re.search(pattern, path.name) or re.search(pattern, text)
                        if hit:
                            bad += 1
                            said.append(f"LEAK {task} {name} {where}：{kind}「{hit.group(0)[:40]}」")
            size[name] = len(letters(talk))
            others = "\n".join(t for arm, t in texts.items() if arm != side["arm"])
            for run in phrases(seen, texts.get(side["arm"], ""), others, prompt)[:5]:
                said.append(f"~ PHRASE {task} {name}：「{run[:40]}」只在一組的規則裡有")
            said.append(f"  {task} {name}：換掉 {n} 處")
        small, large = min(size.values()), max(size.values())
        if large >= ratio * max(small, 1):
            said.append(f"~ LENGTH {task}：{max(size, key=size.get)} 長 {large / max(small, 1):.2f} 倍；評審容易偏愛長的，結論要另外寫明")
        keys.append({"task": task, "X": sides[0]["arm"], "Y": sides[1]["arm"]})
    key.write_text(json.dumps({"seed": seed, "pairs": keys}, ensure_ascii=False, indent=1), encoding="utf-8")
    said.append(f"PAIRS: {'LEAK' if bad else 'CLEAN'} pairs={len(pairs)} leaks={bad}；每一對給評審看兩次，第二次 X、Y 對調")
    return (1 if bad else 0), said


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")  # before argparse: --help prints Chinese text on any console
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("check", "readme", "pairs"))
    ap.add_argument("pack", help="the review pack folder (with manifest.json); pairs: PAIRS.json")
    ap.add_argument("--leak-regex", default=LEAK, help="file-name pattern that leaks a version or verdict")
    ap.add_argument("--min-part-fraction", type=float, default=0.02, help="close-up part's minimum share of the image")
    ap.add_argument("--margin", type=float, default=0.0, help="pixels a subject may extend outside the image")
    ap.add_argument("--out", help="readme: write here instead of PACK/README.md; pairs: the folder for the judges")
    ap.add_argument("--max-file-mb", type=float, default=50.0, help="5.0.0: largest review file in MB (default 50)")
    ap.add_argument("--key", help="pairs: where to write which arm is X (outside --out)")
    ap.add_argument("--rules", action="append", default=[], metavar="ARM=FOLDER", help="pairs: the rule files of one arm")
    ap.add_argument("--seed", default="dw", help="pairs: decides which side is X")
    ap.add_argument("--ratio", type=float, default=1.25, help="pairs: say when one talk is this many times as long")
    a = ap.parse_args(argv)
    if a.action == "pairs":
        if not a.out or not a.key:
            ap.error("pairs needs --out and --key")
        try:
            code, lines = make_pairs(json.loads(pathlib.Path(a.pack).read_text(encoding="utf-8-sig")), a.out, a.key,
                                     dict(r.split("=", 1) for r in a.rules), a.seed, a.ratio)
        except (OSError, ValueError, KeyError, TypeError) as error:
            print(f"PAIRS: NOT_RUN {type(error).__name__}: {str(error)[:200]}")
            return 2
        print("\n".join(lines))
        return code
    pack = pathlib.Path(a.pack).resolve()
    try:
        data = load(pack)
        leak = re.compile(a.leak_regex)
    except (OSError, ValueError, re.error) as error:
        print(f"PACK_CHECK: NOT_RUN {type(error).__name__}: {str(error)[:200]}")
        return 2
    if a.action == "readme":
        target = pathlib.Path(a.out) if a.out else pack / "README.md"
        dw_common().write_text_atomic(target, readme_text(pack, data), newline=None)
        print(f"README written: {target.as_posix()} ({len(pack_files(pack))} file(s) in the pack)")
        return 0
    findings = sampling(data) + image_findings(pack, data, a.margin, a.min_part_fraction) + render_findings(data)
    listed = {i.get("file") for i in data["images"]}
    for name in pack_files(pack):
        if leak.search(pathlib.PurePosixPath(name).stem) or any(leak.search(part) for part in name.split("/")[:-1]):
            findings.append(f"names: {name} carries a version or verdict code (a blind reviewer must not read it)")
        if pathlib.PurePosixPath(name).suffix.lower() in IMAGE and name not in listed and name not in SKIP:
            findings.append(f"files: {name} is in the pack but not in the manifest")
    findings += readme_findings(pack)
    findings += blind_text_findings(pack, data, a.max_file_mb)
    unique, extra = unique_findings(pack, data)
    findings += extra
    # KI-404: names and text that only look like an answer; bound to every file of the pack, kept beside it, not in it
    contents = "\n".join(f"{n} {hashlib.sha256((pack / n).read_bytes()).hexdigest()}" for n in pack_files(pack)) if findings else ""
    findings, said = runtime().director_read("review_pack", pack.parent, findings, r"^(?:names: |blind text: .* holds )", contents)
    for line in said:
        print(f"~ {line}")
    for f in findings:
        print(f"FAIL {f}")
    for name in pack_files(pack):  # 5.0.0 C3W (R-2): a hint only; the verdict below does not change
        if pathlib.PurePosixPath(name).suffix.lower() in TEXT and name != "manifest.json":
            try:
                said = (pack / name).read_text(encoding="utf-8-sig", errors="replace")
            except OSError:
                continue
            for n in prejudge_lines(said):
                print(f"~ WARN PREJUDGE {name} line {n}: tells the reviewer what (not) to find; let it judge (hint only)")
    words = words_in(pack, data)
    if words:  # KI-485: the list of words knows Chinese and English only; whoever sends the pack reads what the reviewer will read
        print("~ NOTE BLIND_WORDS " + runtime().sibling_ask(f"盲審的人會讀到 {len(words)} 句字：", " ⏎ ".join(words), "有哪一句說了好壞、新舊或結果？", "有就拿掉再包一次", "只是說明怎麼看就照送"))
    print(f"PACK_CHECK: {'FAIL' if findings else 'PASS'} images={len(data['images'])} findings={len(findings)} "
          f"unique={unique}")
    return 1 if findings else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, UnicodeError, ValueError) as error:  # one line, never a Traceback
        print(f"PACK_CHECK: NOT_RUN {type(error).__name__}: {str(error)[:200]}")
        sys.exit(2)

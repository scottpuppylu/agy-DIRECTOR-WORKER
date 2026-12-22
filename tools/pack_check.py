"""Check a visual review pack before a reviewer sees it (DIRECTOR-WORK 2.3.0, F1 + F5).

Review packs went out that could not show the defect, or showed one that was not there: frames sampled every 8th frame
of a motion whose key phase lasts 4 (the contact was never in the pack); a camera whose subject left the frame half way;
a "glove close-up" that did not contain the glove; file names that told the blind reviewer which image was the new
version (`_v3`, `_fix`, `_after`); a render setting (motion blur, a lossy format, a lower resolution) that made a smear
the reviewer called a defect; a pack README written from memory that listed files the pack did not hold.

  pack_check.py check  PACK [--leak-regex REGEX] [--min-part-fraction 0.02] [--margin 0]
  pack_check.py readme PACK [--out README.md]
  pack_check.py allow  PACK --file FILE --line N --reason "WHY" [--record FILE]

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
              holds <kind>: <the words found>`, with the `allow` line that lets it through. Lower-case "pass" (the camera passes behind),
              "scoreboard", `3 分鐘` and `2/3 張` are not findings. Scores and conclusions go to the TECHNICAL / ANSWER
              KEY layers, never into the pack.
              6.0.0 (KI-383) the way out for a plain sentence that only holds such a word (a sign in the picture that
              reads 新版): `allow` with the file, the line and a reason. The record is <PACK>.blind_allow.json BESIDE the
              pack, never in it, so the reviewer does not read it (do not send it along); `check` prints `~ ALLOWED`. It
              holds for that text only: a changed line is a finding again. No reason, no record.
size (5.0.0, KI-172): a file over --max-file-mb (default 50) MB is a finding: review files stay at most 50 MB each.

readme: writes PACK/README.md from the objects really in the pack: each file with size and, for PNG, width x height,
  and per manifest image its camera and frame. It holds no verdicts or scores (the blind layer stays blind).

Prints one line per finding and a last line `PACK_CHECK: PASS|FAIL images=n findings=n [allowed=n] unique=n`. Exit 0 PASS, 1 FAIL, 2 the
pack cannot be read. Only reads, except `readme` and `allow`.
"""
import argparse
import datetime
import hashlib
import json
import pathlib
import re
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
     "anchored and the pack is spent", "exit": "write the sentence without the word, or pack_check.py allow PACK --file FILE "
     "--line N --reason WHY (recorded beside the pack, not in it)", "negatives": [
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


def conclusion_hits(text):
    """[(line number, kind, the words found, the line)] of the CONCLUSION patterns found in text."""
    return [(n, kind, found.group(0).strip(), line) for n, line in enumerate(text.splitlines(), 1)
            for kind, pattern in CONCLUSION if (found := re.search(pattern, line))]


def conclusion_kinds(text):
    """5.0.0 (KI-172): [(line number, kind)] of the CONCLUSION patterns found in text."""
    return [(n, kind) for n, kind, _, _ in conclusion_hits(text)]


def allow_file(pack, record=None):
    """Where the allowed lines of a pack are kept: beside it. ValueError for a place in the pack, which the reviewer reads."""
    path = pathlib.Path(record).resolve() if record else pack.with_name(pack.name + ".blind_allow.json")
    if path == pack or pack in path.parents:
        raise ValueError(f"the record {path.name} would lie in the pack, where the reviewer reads it; name a place outside")
    return path


def line_key(line):
    return hashlib.sha256(line.strip().encode("utf-8")).hexdigest()


def allowed_lines(path):
    """{(file, hash of the line): reason} of the record; a row without a reason does not count."""
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    rows = data.get("allowed") if isinstance(data, dict) else None
    return {(r.get("file"), r.get("line_sha256")): r["reason"].strip() for r in rows or [] if isinstance(r, dict)
            and isinstance(r.get("reason"), str) and good_reason(r["reason"])}


def good_reason(text):
    return bool(re.search(r"\w", text or "")) and not re.search(r"<[^<>\n]*>", text)


def pack_text(pack, data, name):
    """The text of a pack file as the blind check reads it (manifest.json: its strings, one per line)."""
    return "\n".join(manifest_strings(data)) if name == "manifest.json" else (pack / name).read_text(encoding="utf-8-sig")


def allow(pack, data, path, name, number, reason):
    """Record one line as looked at and allowed; (exit code, message)."""
    name = pathlib.PurePosixPath(str(name or "").replace("\\", "/")).as_posix()
    if not good_reason(reason):
        return 2, "PACK_ALLOW: NOT_RECORDED --reason says why the sentence gives the reviewer no answer; it was empty"
    if name not in pack_files(pack):
        return 2, f"PACK_ALLOW: NOT_RECORDED {name} is not a file of the pack"
    hits = [h for h in conclusion_hits(pack_text(pack, data, name)) if h[0] == number]
    if not hits:
        return 2, f"PACK_ALLOW: NOT_RECORDED {name} line {number} holds nothing that is stopped"
    book = json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else {"schema": "blind-allow-v1", "allowed": []}
    book["allowed"].append({"file": name, "line": number, "line_sha256": line_key(hits[0][3]), "text": hits[0][3].strip(),
                            "words": [h[2] for h in hits], "reason": reason.strip(),
                            "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds")})
    dw_common().write_text_atomic(path, json.dumps(book, ensure_ascii=False, indent=1) + "\n", newline=None)
    return 0, f"PACK_ALLOW: RECORDED {name} line {number} in {path.as_posix()} (not for the reviewer: do not send it along)"


def manifest_strings(value, key=None):
    if isinstance(value, dict):
        return [s for k, v in value.items() if k not in ("file", "schema") for s in manifest_strings(v, k)]
    if isinstance(value, list):
        return [s for v in value for s in manifest_strings(v, key)]
    return [value] if isinstance(value, str) else []


def blind_text_findings(pack, data, max_mb, allowed=None, passed=None):
    """5.0.0 (KI-172): conclusions in the pack's text and files over the size limit. ALLOWED: allowed_lines; the lines it
    lets through go to PASSED."""
    out = []

    def look(name, text, unit):
        for n, kind, words, line in conclusion_hits(text):
            reason = (allowed or {}).get((name, line_key(line)))
            if reason:
                passed is None or passed.append(f"{name} {unit} {n} ({words}): {reason}")
            else:
                out.append(f"blind text: {name} {unit} {n} holds {kind}: {words[:40]!r}. Write it without the word, or, when it "
                           f"gives the reviewer no answer: pack_check.py allow \"{pack.as_posix()}\" --file \"{name}\" --line {n} "
                           "--reason \"...\"")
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
        look(name, text, "line")
    look("manifest.json", pack_text(pack, data, "manifest.json"), "string")
    return out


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


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")  # before argparse: --help prints Chinese text on any console
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("check", "readme", "allow"))
    ap.add_argument("pack", help="the review pack folder (with manifest.json)")
    ap.add_argument("--leak-regex", default=LEAK, help="file-name pattern that leaks a version or verdict")
    ap.add_argument("--min-part-fraction", type=float, default=0.02, help="close-up part's minimum share of the image")
    ap.add_argument("--margin", type=float, default=0.0, help="pixels a subject may extend outside the image")
    ap.add_argument("--out", help="readme: write here instead of PACK/README.md")
    ap.add_argument("--max-file-mb", type=float, default=50.0, help="5.0.0: largest review file in MB (default 50)")
    ap.add_argument("--file", help="allow: the file in the pack")
    ap.add_argument("--line", type=int, help="allow: its line (for manifest.json the string number `check` prints)")
    ap.add_argument("--reason", help="allow: why the sentence gives the reviewer no answer")
    ap.add_argument("--record", help="allow / check: the record, outside the pack (default <PACK>.blind_allow.json)")
    a = ap.parse_args(argv)
    pack = pathlib.Path(a.pack).resolve()
    try:
        data = load(pack)
        record = allow_file(pack, a.record)
        allowed, passed = allowed_lines(record), []
        leak = re.compile(a.leak_regex)
    except (OSError, ValueError, re.error) as error:
        print(f"PACK_CHECK: NOT_RUN {type(error).__name__}: {str(error)[:200]}")
        return 2
    if a.action == "readme":
        target = pathlib.Path(a.out) if a.out else pack / "README.md"
        dw_common().write_text_atomic(target, readme_text(pack, data), newline=None)
        print(f"README written: {target.as_posix()} ({len(pack_files(pack))} file(s) in the pack)")
        return 0
    if a.action == "allow":
        code, said = allow(pack, data, record, a.file, a.line, a.reason)
        print(said)
        return code
    findings = sampling(data) + image_findings(pack, data, a.margin, a.min_part_fraction) + render_findings(data)
    listed = {i.get("file") for i in data["images"]}
    for name in pack_files(pack):
        if leak.search(pathlib.PurePosixPath(name).stem) or any(leak.search(part) for part in name.split("/")[:-1]):
            findings.append(f"names: {name} carries a version or verdict code (a blind reviewer must not read it)")
        if pathlib.PurePosixPath(name).suffix.lower() in IMAGE and name not in listed and name not in SKIP:
            findings.append(f"files: {name} is in the pack but not in the manifest")
    findings += readme_findings(pack)
    findings += blind_text_findings(pack, data, a.max_file_mb, allowed, passed)
    unique, extra = unique_findings(pack, data)
    findings += extra
    for f in findings:
        print(f"FAIL {f}")
    for line in passed:
        print(f"~ ALLOWED {line}")
    for name in pack_files(pack):  # 5.0.0 C3W (R-2): a hint only; the verdict below does not change
        if pathlib.PurePosixPath(name).suffix.lower() in TEXT and name != "manifest.json":
            try:
                said = (pack / name).read_text(encoding="utf-8-sig", errors="replace")
            except OSError:
                continue
            for n in prejudge_lines(said):
                print(f"~ WARN PREJUDGE {name} line {n}: tells the reviewer what (not) to find; let it judge (hint only)")
    print(f"PACK_CHECK: {'FAIL' if findings else 'PASS'} images={len(data['images'])} findings={len(findings)} "
          f"{f'allowed={len(passed)} ' if passed else ''}unique={unique}")
    return 1 if findings else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, UnicodeError, ValueError) as error:  # one line, never a Traceback
        print(f"PACK_CHECK: NOT_RUN {type(error).__name__}: {str(error)[:200]}")
        sys.exit(2)

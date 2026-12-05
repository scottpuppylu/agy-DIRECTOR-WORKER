#!/usr/bin/env python3
"""Regenerate the language word lists in vocabulary.json from the OpenCC dictionary files (4.0.0, P-LANG).

  lang_vocab_gen.py --opencc DIR [--vocab vocabulary.json] [--check]

DIR holds three files of OpenCC's data/dictionary folder (Apache-2.0, https://github.com/BYVoid/OpenCC), fetched as
plain data and never run:

  STCharacters.txt   simplified -> traditional characters
  TSCharacters.txt   traditional -> simplified characters
  TWPhrases.txt      mainland terms -> Taiwan terms

It writes three keys at the end of vocabulary.json (any older copy of them is replaced; the rest of the file is kept
byte for byte):

  _lang_source           where the lists come from: URL, license, the three files' SHA-256, this command
  lang_simplified_only   characters used only in simplified Chinese: a key of STCharacters that is not one of its
                         own traditional forms and is not a key of TSCharacters (so 后, 里, 面 and other characters
                         both scripts share stay out)
  lang_terms_cn          mainland term -> Taiwan term, from TWPhrases: two characters or more, no transliterated
                         names (a `·` in the key), no term whose Taiwan form is the term itself, and not the words of
                         TERMS_SHARED (Taiwan writes them too, or they hide inside common words)

--check writes nothing: exit 0 when vocabulary.json already holds what the files give, 1 when it differs. Exit 2 when
a file is missing or unreadable. lang_check.py reads the lists; it never reads OpenCC itself.
"""
import argparse
import hashlib
import json
import pathlib
import sys


def dw_common():
    """tools/_common.py loaded by path (the tools run under python -I): atomic writes (4.0.0 N6)."""
    import importlib.util  # noqa: PLC0415
    import pathlib as _pathlib  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dw_common", _pathlib.Path(__file__).with_name("_common.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

URL = "https://raw.githubusercontent.com/BYVoid/OpenCC/master/data/dictionary/"
FILES = ("STCharacters.txt", "TSCharacters.txt", "TWPhrases.txt")
KEYS = ("_lang_source", "lang_simplified_only", "lang_terms_cn")
# Mainland terms of TWPhrases that Taiwan writes too, or that match inside ordinary words (的士 in 的士兵,
# 加納 in 增加納入, 在線 in 在線上); a warning on them would be noise.
TERMS_SHARED = ("保存", "文件", "查看", "局部", "呼出", "聲明", "聯繫", "連接", "通信", "屏蔽", "截取", "禁用", "映射",
                "視圖", "項目", "類型", "性能", "公元", "圖像", "參數", "函數", "優化", "拷貝", "觸摸", "調製", "發佈",
                "發送", "仿真", "盤片", "溢出", "像素", "元音", "輔音", "重裝", "字體", "圖庫", "網卡", "聲卡", "胰腺",
                "詞組", "萬象", "算子", "奔馳", "丁當", "的士", "加納", "在線", "設置", "凱奇", "拉洛", "拉莫", "福雷",
                "薩蒂", "賴希", "歐拉", "權限", "腳本", "導入", "綁定", "組件", "子程序", "虛擬機")
ROW = 40  # characters per string of lang_simplified_only, so no line of vocabulary.json gets too long


def table(path):
    """key -> list of values of one OpenCC dictionary file (`key<TAB>value value ...`, `#` comment lines)."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#") or "\t" not in line:
            continue
        key, values = line.split("\t", 1)
        out[key] = values.split()
    return out


def build(folder):
    st, ts, tw = (table(folder / name) for name in FILES)
    simplified = "".join(sorted(k for k, v in st.items() if len(k) == 1 and k not in v and k not in ts))
    terms = {k: v[0] for k, v in sorted(tw.items())
             if len(k) >= 2 and "·" not in k and k not in v and k not in TERMS_SHARED}
    source = {
        "url": URL,
        "project": "OpenCC (Open Chinese Convert), https://github.com/BYVoid/OpenCC",
        "license": "Apache-2.0",
        "files": {name: hashlib.sha256((folder / name).read_bytes()).hexdigest() for name in FILES},
        "made_by": "python -I -X utf8 tools/lang_vocab_gen.py --opencc <folder with the three files>",
        "note": "Data only. lang_simplified_only: characters only simplified Chinese uses; lang_terms_cn: mainland "
                "term -> Taiwan term (a reminder, never an error).",
    }
    return source, simplified, terms


def block(source, simplified, terms):
    """The JSON text of the three keys, indented like the rest of vocabulary.json."""
    rows = [simplified[i:i + ROW] for i in range(0, len(simplified), ROW)]
    lines = [f'  "_lang_source": {json.dumps(source, ensure_ascii=False)},',
             '  "lang_simplified_only": [']
    lines += [f"    {json.dumps(r, ensure_ascii=False)}," for r in rows]
    lines[-1] = lines[-1].rstrip(",")
    lines += ["  ],", '  "lang_terms_cn": {']
    pairs = [f"{json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}" for k, v in terms.items()]
    row = []
    for pair in pairs:
        if row and len(", ".join(row + [pair])) > 70:
            lines.append("    " + ", ".join(row) + ",")
            row = []
        row.append(pair)
    if row:
        lines.append("    " + ", ".join(row))
    lines.append("  }")
    return "\n".join(lines)


def merged(text, new_block):
    """vocabulary.json text with the three keys (re)written at its end; everything before them is kept."""
    nl = "\r\n" if "\r\n" in text else "\n"
    body = text.replace("\r\n", "\n")
    cut = body.find(',\n  "_lang_source"')
    if cut < 0:
        cut = body.rstrip().rfind("\n}")
    head = body[:cut].rstrip()
    return (head + ",\n" + new_block + "\n}\n").replace("\n", nl)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help prints during parsing
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--opencc", required=True, help="folder with STCharacters.txt, TSCharacters.txt, TWPhrases.txt")
    p.add_argument("--vocab", default=str(pathlib.Path(__file__).resolve().parent / "vocabulary.json"))
    p.add_argument("--check", action="store_true", help="compare only; write nothing")
    a = p.parse_args(argv)
    folder, vocab = pathlib.Path(a.opencc), pathlib.Path(a.vocab)
    try:
        source, simplified, terms = build(folder)
        old = vocab.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"LANG_VOCAB: INVALID {exc}")
        return 2
    new = merged(old, block(source, simplified, terms))
    json.loads(new)  # never write a file gate_check.py cannot read
    same = new == old
    if a.check:
        print(f"LANG_VOCAB: {'SAME' if same else 'DIFFERENT'} simplified={len(simplified)} terms={len(terms)}")
        return 0 if same else 1
    if not same:
        dw_common().write_bytes_atomic(vocab, new.encode("utf-8"))
    print(f"LANG_VOCAB: {'UNCHANGED' if same else 'WRITTEN'} simplified={len(simplified)} terms={len(terms)} "
          f"bytes={len(new.encode('utf-8'))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

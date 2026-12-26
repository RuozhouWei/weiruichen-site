#!/usr/bin/env python3
"""Extract essay text into assets/js/data-texts.js.

Usage: python3 tools/build_texts.py /path/to/weiruichenstudio.com [site_root]
Needs pandoc and pdftotext on PATH. Each essay becomes a list of blocks:
["h", "heading"] or ["p", "paragraph"], per language.
"""
import json, re, subprocess, sys, unicodedata
from pathlib import Path

SRC = Path(sys.argv[1]) / "3.艺评"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent.parent


def run(*a):
    return subprocess.run(a, capture_output=True, text=True).stdout


def void_flame():
    f = next(SRC.glob("*虚空之焰*.docx"))
    lines = [l.strip() for l in run("pandoc", str(f), "-t", "plain", "--wrap=none").splitlines()]
    blocks, skip_caption = [], False
    for l in lines[5:]:  # skip title, subtitle, byline
        if not l:
            continue
        if l == "[]":
            skip_caption = True
            continue
        if skip_caption:
            skip_caption = False
            if len(l) < 60:
                continue
        if l == "关于作者":
            blocks.append(["h", l])
            continue
        if re.match(r"^(引言|结语|[一二三四五六七八九十]、)", l) and len(l) < 50:
            blocks.append(["h", l])
        else:
            blocks.append(["p", l])
    # keep only the author's role line from the bio
    i = blocks.index(["h", "关于作者"])
    return blocks[:i] + [["h", "关于作者"], ["p", "惠书文，策展人、批评家、艺术史论研究者。"]]


def fixcjk(t):
    """Map Kangxi / supplement radicals that PDF fonts emit to normal ideographs."""
    extra = {"\u2ea0": "民", "\u2ec4": "西", "\u2ed8": "青", "\u2ed1": "長", "\u2ec9": "車", "\u2ee3": "骨"}
    return "".join(extra.get(c) or (unicodedata.normalize("NFKC", c) if 0x2F00 <= ord(c) <= 0x2FDF else c) for c in t)


def paras(lines, heads):
    out, buf = [], []
    full = max(len(l.strip()) for l in lines)
    for l in lines:
        l = l.strip()
        if not l or "Courtesy" in l:
            if buf:
                out.append(["p", "".join(buf) if re.search(r"[一-鿿]", buf[0]) else " ".join(buf)])
                buf = []
            continue
        if l in heads:
            if buf:
                out.append(["p", " ".join(buf)]); buf = []
            out.append(["h", l])
            continue
        buf.append(l)
        if len(l) < full * 0.8:  # short line = paragraph end
            out.append(["p", "".join(buf) if re.search(r"[一-鿿]", l) else " ".join(buf)])
            buf = []
    if buf:
        out.append(["p", " ".join(buf)])
    return out


def fire_and_ash():
    f = next(SRC.glob("The Fire and the Ash*.pdf"))
    t = fixcjk(run("pdftotext", str(f), "-"))
    en = t[t.index("Strike a match."): t.index("open, resonant narrative.") + 25]
    zh = t[t.index("劃一根火柴"): t.index("開放性敘事。") + 6]
    en_h = {"Material and Samsara: Wood, Matches, and the Bed", "Transposing the Frame: A Wordless Manifesto",
            "Zen in the Making: A Somatic Practice", "The Future of Ash: An Unfinished Site"}
    zh_h = {"物質與輪回：木頭、火柴與床", "構框的移用：無字宣言", "劈柴擔水，無非妙道", "灰燼的未來：未完成現場"}
    en_l = [l for l in en.splitlines() if not re.match(r"^(Rebirth|Life Matrix|Shanshui)\s?[–-]", l)]
    zh_l = [l for l in zh.splitlines() if not l.startswith("Rebirth")]
    return {"en": paras(en_l, en_h), "zh": paras(zh_l, zh_h)}


if __name__ == "__main__":
    # Essays typed in by hand (e.g. "flames-to-dust") stay as they are; only these two are regenerated.
    path = OUT / "content/texts.json"
    data = json.loads(path.read_text("utf-8")) if path.exists() else {}
    data.update({"void-flame": {"zh": void_flame()}, "fire-and-ash": fire_and_ash()})
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in data.items():
        print(k, {l: len(b) for l, b in v.items()})

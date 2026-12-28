#!/usr/bin/env python3
"""Build web images + data-media.js from the studio source folder.

Usage:
  python3 tools/build_media.py /path/to/weiruichenstudio.com  [site_root]

What it does
  * Parses every artwork filename in 1.作品 (pattern: 《标题》（局部）-尺寸-材料- 年份.jpg)
    into structured, bilingual metadata (English via the dictionaries below).
  * Writes resized JPEGs:  assets/img/works/<slug>.jpg (1800px) and <slug>-t.jpg (800px)
                           assets/img/shows/<show>/<n>.jpg (1600px) + cover-t.jpg
  * Makes the WebP copies the pages use (tools/build_webp.py)
  * Writes assets/js/data-media.js  (window.MEDIA = {works:[...], shows:{...}})

To add a new work: drop the file into the right 1.作品 sub-folder, add its English
title to TITLES (and any new material to MEDIA_EN), then re-run this script.
Files still downloading (*.baiduyun.p.downloading) are skipped and reported.
"""
import json, re, subprocess, sys, unicodedata
from pathlib import Path
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = None
SRC = Path(sys.argv[1])
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent.parent

# ---- English dictionaries --------------------------------------------------
TITLES = {  # zh title -> (slug, en title)
    "草生佛头": ("grass-buddha-heads", "Grass-Grown Buddha Heads"),
    "视悟系列--信仰1号": ("seeing-faith-no1", "Shiwu — Faith No. 1"),
    "视悟系列--信仰制造者": ("seeing-faith-maker", "Shiwu — The Faith Maker"),
    "视悟系列--信仰的磁场": ("seeing-magnetic-field", "Shiwu — Magnetic Field of Faith"),
    "视悟系列--信仰的部件": ("seeing-parts-of-faith", "Shiwu — Parts of Faith"),
    "视悟系列--庄严": ("seeing-solemnity", "Shiwu — Solemnity"),
    "视悟系列--无中生有": ("seeing-from-nothing", "Shiwu — Something from Nothing"),
    "视悟系列--木相": ("seeing-wooden-form", "Shiwu — Muxiang"),
    "视悟系列--生活佛": ("seeing-living-buddha", "Shiwu — Living Buddha"),
    "视悟系列--讲经": ("seeing-sermon", "Shiwu — The Sermon"),
    "把我信仰快递给你-01": ("express-my-faith-01", "Express My Faith to You – 01"),
    "把我信仰快递给你-02": ("express-my-faith-02", "Express My Faith to You – 02"),
    "把我信仰快递给你-03": ("express-my-faith-03", "Express My Faith to You – 03"),
    "把我信仰快递给你-4": ("express-my-faith-04", "Express My Faith to You – 4"),
    "游戏人生-三角": ("game-of-life-triangle", "Game of Life – Triangle"),
    "游戏人生-叉": ("game-of-life-cross", "Game of Life – Cross"),
    "游戏人生-圆": ("game-of-life-circle", "Game of Life – Circle"),
    "游戏人生-方": ("game-of-life-square", "Game of Life – Square"),
    "视角": ("perspective", "Perspective"),
    "山水-01": ("shanshui-01", "Shanshui – 01"),
    "火柴宣言No.1": ("matchstick-manifesto-01", "Matchstick Manifesto No. 1"),
    **{f"生命矩阵-0{i}": (f"life-matrix-0{i}", f"Life Matrix – 0{i}") for i in range(1, 10)},
    **{f"重生-0{i}": (f"rebirth-0{i}", f"Rebirth – 0{i}") for i in range(1, 10)},
    **{f"火柴物语-0{i}": (f"matchstick-tales-0{i}", f"The Matchstick Story – 0{i}") for i in range(1, 10)},
    "108个信号": ("108-signals", "108 Signals"),
    "Smile": ("smile", "Smile"),
    "入定-1": ("samadhi-1", "Samadhi – 1"),
    "入定-2": ("samadhi-2", "Samadhi – 2"),
    "凡花-1": ("ordinary-flowers-1", "Ordinary Flowers – 1"),
    "凡花-2": ("ordinary-flowers-2", "Ordinary Flowers – 2"),
    "凡花-3": ("ordinary-flowers-3", "Ordinary Flowers – 3"),
    "制造信仰-1": ("manufacturing-faith-1", "Manufacturing Faith – 1"),
    "制造信仰-2": ("manufacturing-faith-2", "Manufacturing Faith – 2"),
    "制造信仰-4": ("manufacturing-faith-4", "Manufacturing Faith – 4"),
    "无形": ("formless", "Formless"),
    "灰色地带-01": ("grey-zone-01", "Grey Zone – 01"),
    "灰色地带-02": ("grey-zone-02", "Grey Zone – 02"),
    "生活笑料L": ("lifes-jokes-l", "Shenghuo Xiaoliao (L)"),
    "生活笑料R": ("lifes-jokes-r", "Shenghuo Xiaoliao (R)"),
    "那一刻我相信石头会说话": ("stones-could-speak", "That Moment I Believed Stones Could Speak"),
}
MEDIA_EN = {
    "椴木": "basswood", "火柴": "matches", "麻布": "linen", "麻布料": "linen",
    "银盐相片": "silver gelatin print", "老相框": "vintage frame", "手工染布": "hand-dyed cloth",
    "民国实木床饰板": "Republic-era carved bed panel", "艺术微喷": "archival pigment print",
    "防腐木": "treated timber", "喷漆": "spray paint", "香樟木": "camphor wood", "木板": "wood panel",
    "不锈钢喷漆": "spray-painted stainless steel", "布面丙烯": "acrylic on canvas",
    "纸本水墨": "ink on paper", "土纸": "handmade paper", "油画": "oil", "丙烯": "acrylic",
    "水墨": "ink", "炭笔": "charcoal",
}
CATS = {"摄影": "photography", "绘画": "painting", "架上综合材料": "mixed"}
SKIP = ".baiduyun.p.downloading"
IMG_EXT = {".jpg", ".jpeg", ".png"}
skipped = []


def nk(s):  # natural sort key
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s)]


def save(src, dst, edge, q=80):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and dst.stat().st_mtime > src.stat().st_mtime:
        with Image.open(dst) as d:
            return d.size
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((edge, edge), Image.LANCZOS)
        im.save(dst, "JPEG", quality=q, optimize=True, progressive=True)
        return im.size


def media_en(zh):
    return ", ".join(MEDIA_EN.get(p.strip(), p.strip()) for p in re.split(r"[、,，]", zh))


def size_en(s):
    if not s:
        return ""
    s = s.replace("尺寸可变", "Dimensions variable").replace("、", ", ")
    s = re.sub(r"cm\s*[x×]\s*(\d+)", r" cm × \1", s)
    s = re.sub(r"(\d)cm", r"\1 cm", s)
    return s.replace("×", " × ").replace("  ", " ")


PAT = re.compile(r"^《(?P<t>[^》]+)》(?P<detail>（局部\d*）)?-(?:(?P<size>[^-]*(?:cm|可变)[^-]*)-)?"
                 r"(?P<med>[^-]+)-\s*(?P<year>\d{4}(?:-\d{4})?)\s*$")


def build_works():
    works, order = {}, []
    root = SRC / "1.作品"
    for f in sorted(root.rglob("*"), key=lambda p: nk(str(p))):
        if not f.is_file():
            continue
        if f.name.endswith(SKIP):
            skipped.append(str(f.relative_to(SRC)))
            continue
        if f.suffix.lower() not in IMG_EXT:
            continue
        stem = unicodedata.normalize("NFC", f.name)
        while Path(stem).suffix.lower() in IMG_EXT:
            stem = Path(stem).stem
        m = PAT.match(stem.strip())
        if not m:
            print("!! could not parse", f.name)
            continue
        t = m["t"].strip()
        if t not in TITLES:
            print("!! no English title for", t)
            continue
        slug, en = TITLES[t]
        rel = f.relative_to(root).parts
        cat = CATS.get(rel[0], "other")
        series = "matchstick" if "火柴计划" in str(f.parent) else ("seeing" if t.startswith("视悟") else "")
        if slug not in works:
            works[slug] = {
                "slug": slug, "cat": cat, "series": series,
                "title": {"zh": t.replace("视悟系列--", "视悟系列 · "), "en": en},
                "year": m["year"], "size": {"zh": re.sub(r"cm\s*x", "cm×", m["size"] or ""), "en": size_en(m["size"])},
                "medium": {"zh": m["med"].strip(), "en": media_en(m["med"])},
                "images": [],
            }
            order.append(slug)
        w = works[slug]
        n = len(w["images"])
        name = slug if n == 0 else f"{slug}-{n}"
        wh = save(f, OUT / f"assets/img/works/{name}.jpg", 1800)
        save(f, OUT / f"assets/img/works/{name}-t.jpg", 800, 76)
        w["images"].append({"src": f"assets/img/works/{name}.jpg", "thumb": f"assets/img/works/{name}-t.jpg",
                            "w": wh[0], "h": wh[1], "detail": bool(m["detail"])})
        if not m["detail"] and n:  # main image arrived after a detail: put it first
            w["images"].insert(0, w["images"].pop())
    return [works[s] for s in order]


SHOWS = {  # folder name -> slug (copy text lives in content.js)
    "2016把我信仰快递给你": "2016-express-my-faith",
    "2021无形无色": "2021-formless-colourless",
    "2023记录信仰": "2023-recording-faith",
    "2025虚空": "2025-void",
    "1.2026BOAR，茂美术馆": "2026-roar-mall-galleries",
    "2.2026隅·光，叁柒贰叁美术馆": "2026-corner-light",
    "3.2025 尘归尘，庇护教堂": "2025-ashes-to-ashes",
    "4.2025 机·智第十八届上海青年美术大展，刘海粟美术馆": "2025-shanghai-youth-art",
    "5.2025 穿越时空的中国礼物，海峡孔院": "2025-chinese-gifts",
    "6.2024 “时尚·敦煌”, 大沪联合艺术空间": "2024-fashion-dunhuang",
    "7.2024 “秘色·敦煌”海上青年艺术家作品邀请展, 山塘街状元雕花楼": "2024-mise-dunhuang",
}


def build_shows():
    out = {}
    for d in sorted((SRC / "2.展览").glob("*/*")):
        if not d.is_dir():
            continue
        slug = SHOWS.get(unicodedata.normalize("NFC", d.name))
        if not slug:
            print("!! unmapped exhibition folder", d.name)
            continue
        files = []
        for f in sorted(d.iterdir(), key=lambda p: nk(p.name)):
            if f.name.endswith(SKIP):
                skipped.append(str(f.relative_to(SRC)))
            elif f.suffix.lower() in IMG_EXT:
                files.append(f)
        posters = [f for f in files if "海报" in f.name]
        views = [f for f in files if f not in posters]
        imgs = []
        for i, f in enumerate(posters + views):
            wh = save(f, OUT / f"assets/img/shows/{slug}/{i + 1}.jpg", 1600, 78)
            imgs.append({"src": f"assets/img/shows/{slug}/{i + 1}.jpg", "w": wh[0], "h": wh[1],
                         "poster": f in posters})
        if imgs:
            cover = views[0] if views else posters[0]
            save(cover, OUT / f"assets/img/shows/{slug}/cover-t.jpg", 900, 76)
        out[slug] = {"images": imgs, "cover": f"assets/img/shows/{slug}/cover-t.jpg" if imgs else ""}
    return out


def build_misc():
    about = SRC / "5.关于"
    for f in about.glob("*头像*"):
        save(f, OUT / "assets/img/about/portrait.jpg", 1400, 80)
    for f in (SRC / "4.新闻").glob("*.jpg"):
        save(f, OUT / "assets/img/press/china-art-weekly-2025-11-03.jpg", 2200, 82)


if __name__ == "__main__":
    works = build_works()
    shows = build_shows()
    build_misc()
    subprocess.run([sys.executable, str(OUT / "tools/build_webp.py")], check=True)
    js = "/* Generated by tools/build_media.py — re-run it after adding files. */\nwindow.MEDIA = " + \
         json.dumps({"works": works, "shows": shows}, ensure_ascii=False, indent=1) + ";\n"
    (OUT / "content/media.json").write_text(json.dumps({"works": works, "shows": shows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(works)} works, {sum(len(s['images']) for s in shows.values())} exhibition images")
    if skipped:
        print("Skipped (incomplete downloads):\n  " + "\n  ".join(skipped))

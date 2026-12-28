#!/usr/bin/env python3
"""Generate every HTML page of the site from content/*.json.

Usage:  python3 tools/build_site.py            (run from anywhere)

Edit words in content/site.json, then re-run. Artwork/exhibition images and
metadata come from content/media.json (tools/build_media.py); essay text from
content/texts.json (tools/build_texts.py).

Each page carries both languages: elements with class "zh" / "en"; the 中/EN
switch (assets/js/main.js) shows one set. Search engines see both.
"""
from itertools import combinations
import json, re
from datetime import date as date_cls
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
S = json.loads((ROOT / "content/site.json").read_text("utf-8"))
M = json.loads((ROOT / "content/media.json").read_text("utf-8"))
TX = json.loads((ROOT / "content/texts.json").read_text("utf-8"))
UI = S["ui"]
DOMAIN = S["domain"].rstrip("/") + "/"
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

e = lambda s: escape(str(s or ""), quote=True)


def yr(w):
    return int(str(w["year"])[-4:])


# Only the first letter of the English medium is a capital ("Basswood, matches, linen").
for w in M["works"]:
    en = w["medium"].get("en", "")
    w["medium"]["en"] = en[:1].upper() + en[1:]
# Portfolio order: the matchstick works first, in this order (newest series first, each series
# counting down), then everything else newest first.
MATCH_ORDER = (["shanshui-01", "matchstick-manifesto-01"]
               + [f"rebirth-{n:02d}" for n in range(7, 0, -1)]
               + [f"life-matrix-{n:02d}" for n in range(9, 0, -1)]
               + [f"matchstick-tales-{n:02d}" for n in range(5, 0, -1)])
_rank = {slug: i for i, slug in enumerate(MATCH_ORDER)}
WORKS = sorted(M["works"], key=lambda w: (0, _rank[w["slug"]]) if w["slug"] in _rank else (1, -yr(w)))
WORK = {w["slug"]: w for w in WORKS}
SHOWS = S["shows"]
SHOW = {s["slug"]: s for s in SHOWS if s.get("slug")}
FILTERS = ["all", "matchstick", "painting", "photography", "mixed"]


def B(zh, en=None, tag="span", cls=""):
    """Bilingual element. B({'zh':..,'en':..}) or B(zh, en)."""
    if isinstance(zh, dict):
        zh, en = zh.get("zh", ""), zh.get("en", "")
    en = zh if en is None else en
    if zh == en:
        if tag == "span" and not cls:
            return e(zh)
        attr = f' class="{cls}"' if cls else ""
        return f"<{tag}{attr}>{e(zh)}</{tag}>"
    zc, ec = f"zh {cls}".strip(), f"en {cls}".strip()
    return f'<{tag} class="{zc}">{e(zh)}</{tag}><{tag} class="{ec}">{e(en)}</{tag}>'


def tr(**attrs):
    """Attributes in the visitor's language, e.g. tr(aria_label=("菜单", "Menu"), alt=(zh, en)).
    The Chinese value is written first; main.js swaps every one when the language changes, so
    screen readers hear labels and alt text in one language, not both run together."""
    out = []
    for k, (zh, en) in attrs.items():
        k = k.replace("_", "-")
        out.append(f'{k}="{e(zh)}" data-zh-{k}="{e(zh)}" data-en-{k}="{e(en)}"')
    return " ".join(out) + " data-i18n"


def tru(attr, key):
    """tr() with a UI string from site.json."""
    return tr(**{attr: (UI["zh"][key], UI["en"][key])})


_dims = {}


def dims(path):
    """(width, height) of a JPEG or PNG under ROOT, read from its header; None if unknown."""
    if path not in _dims:
        _dims[path] = None
        try:
            b = (ROOT / path).read_bytes()
            if b[:8] == b"\x89PNG\r\n\x1a\n":
                _dims[path] = (int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big"))
            elif b[:2] == b"\xff\xd8":
                i = 2
                while i < len(b) - 9:
                    if b[i] != 0xFF:
                        i += 1
                        continue
                    mk = b[i + 1]
                    if mk in (0xD8, 0x01, 0xFF) or 0xD0 <= mk <= 0xD7:
                        i += 1 if mk == 0xFF else 2
                        continue
                    if 0xC0 <= mk <= 0xCF and mk not in (0xC4, 0xC8, 0xCC):
                        _dims[path] = (int.from_bytes(b[i + 7:i + 9], "big"), int.from_bytes(b[i + 5:i + 7], "big"))
                        break
                    i += 2 + int.from_bytes(b[i + 2:i + 4], "big")
        except OSError:
            pass
    return _dims[path]


def wh(path):
    """width/height attributes, so the browser reserves the space before the image arrives."""
    d = dims(path)
    return f' width="{d[0]}" height="{d[1]}"' if d else ""


def srcset(im):
    """srcset with real pixel widths: the thumb is 800px on its long edge, the full image as stored."""
    tw = round(im["w"] * 800 / max(im["w"], im["h"]))
    return f'srcset="@/{e(im["thumb"])} {tw}w, @/{e(im["src"])} {im["w"]}w"'


def webp(src, sizes):
    """srcset of the WebP copies of a photo (tools/build_webp.py), "" if there are none.
    With sizes, the browser picks from every width; without, only the same-size copy is offered,
    so layouts that rely on the photo's natural size are unchanged."""
    base = src.removesuffix(".jpg")
    if not (ROOT / f"{base}.webp").exists() or not dims(src):
        return ""
    if not sizes:
        return f"@/{base}.webp"
    found = [(f"{base}-{n}.webp", n) for n in (800, 1200)] + [(f"{base}.webp", dims(src)[0])]
    if dims(f"{base}-t.jpg"):
        found.insert(0, (f"{base}-t.webp", dims(f"{base}-t.jpg")[0]))
    return ", ".join(f"@/{p} {n}w" for p, n in found if (ROOT / p).exists())


def pictures(html):
    """Wrap each photo in <picture> with its WebP copies; the JPEG stays as the fallback."""
    def fix(m):
        tag = m[0]
        sizes = re.search(r' sizes="([^"]*)"', tag)
        # a tag showing the thumbnail but giving sizes can use every width of the full photo
        src = m[1].replace("-t.jpg", ".jpg") if sizes else m[1]
        found = webp(src, sizes)
        return f'<picture><source type="image/webp" srcset="{found}"{sizes[0] if sizes else ""}>{tag}</picture>' if found else tag
    return re.sub(r'<img [^>]*?\bsrc="@/([^"]+\.jpg)"[^>]*>', fix, html)


def title_alt(w, extra=("", "")):
    return tr(alt=(w["title"]["zh"] + extra[0], w["title"]["en"] + extra[1]))


def u(key, n=None, tag="span"):
    zh, en = UI["zh"][key], UI["en"][key]
    if n is not None:
        zh, en = zh.replace("{n}", str(n)), en.replace("{n}", str(n))
    return B(zh, en, tag)


def L(o, lang):
    return o.get(lang) or o.get("zh") or o.get("en") or "" if isinstance(o, dict) else (o or "")


def date(d):
    if not d:
        return ""
    y, m, dd = map(int, d.split("-"))
    return B(f"{y}.{m:02d}.{dd:02d}", f"{dd} {MON[m - 1]} {y}")


def in_filter(w, f):
    return f == "all" or w["series"] == f or w["cat"] == f


def series_key(w):
    return w["series"] or w["cat"]


def place(s):
    return B(", ".join(x for x in [L(s["venue"], "zh"), L(s["city"], "zh")] if x).replace(", ", "，"),
             ", ".join(x for x in [L(s["venue"], "en"), L(s["city"], "en")] if x))


NAV = [("about", "about.html"), ("works", "portfolio.html"), ("exhibitions", "exhibitions.html"),
       ("texts", "criticism.html"), ("news", "news.html")]


def public_path(path):
    """Address of a page as visitors see it: no .html, and the home page is the site root."""
    return "" if path == "index.html" else path.removesuffix(".html")


def short_links(html):
    """Drop .html from links within the site (the host serves about.html at /about).
    Links to other websites are left alone."""
    def fix(m):
        up, name, frag = m.groups()
        return f'href="{(up or "./") if name == "index" else up + name}{frag}"'
    return re.sub(r'href="((?:\.\./)*)([\w/-]+)\.html((?:#[^"]*)?)"', fix, html)


def page(path, active, title, body, desc=None, image="assets/img/works/rebirth-01.jpg"):
    depth = path.count("/")
    p = "../" * depth
    body = pictures(body)
    body = body.replace('="@/', f'="{p}').replace(", @/", f", {p}")  # @/ = site root (also later srcset entries)
    tz = (L(title, "zh") + " | " if title else "") + "陈惟蕊 Weirui Chen"
    te = (L(title, "en") + " | " if title else "") + "Weirui Chen 陈惟蕊"
    desc = desc or {"zh": "陈惟蕊（Weirui Chen）艺术家官方网站：作品、展览、简历、艺评与新闻。",
                    "en": "Official website of artist Weirui Chen: portfolio, exhibitions, CV, criticism and news."}
    url = DOMAIN + public_path(path)
    nav = "".join(f'<a href="{p}{href}"{" aria-current=\"page\"" if k == active else ""}>{u(k)}</a>' for k, href in NAV)
    c = S["contact"]
    foot = "".join(f'<a href="{p}{href}">{u(k)}</a>' for k, href in NAV)
    if c.get("email"):
        foot += f'<a href="mailto:{e(c["email"])}">{e(c["email"])}</a>'
    if c.get("instagram"):
        foot += f'<a href="https://www.instagram.com/{e(c["instagram"])}" target="_blank" rel="noopener noreferrer">Instagram</a>'
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "name": "Weirui Chen 陈惟蕊", "url": DOMAIN, "inLanguage": ["zh-CN", "en"]},
        {"@type": "Person", "name": "Weirui Chen", "alternateName": "陈惟蕊", "url": DOMAIN, "jobTitle": "Artist",
         "birthDate": "1982", "birthPlace": "Shanghai", "alumniOf": {"@type": "CollegeOrUniversity", "name": "China Academy of Art"}}]}
    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-lang="zh" data-title-zh="{e(tz)}" data-title-en="{e(te)}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{e(tz)}</title>
  <script>(function(){{var l;try{{l=localStorage.getItem("wc-lang")}}catch(x){{}}if(l!=="zh"&&l!=="en")l=(navigator.language||"zh").toLowerCase().indexOf("zh")===0?"zh":"en";var d=document.documentElement;d.setAttribute("data-lang",l);d.lang=l==="zh"?"zh-CN":"en";document.title=d.getAttribute("data-title-"+l);}})()</script>
  <meta name="description" content="{e(L(desc, 'zh'))} {e(L(desc, 'en'))}">
  <meta name="author" content="Weirui Chen 陈惟蕊">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <link rel="canonical" href="{e(url)}">
  <meta property="og:title" content="{e(tz)}">
  <meta property="og:description" content="{e(L(desc, 'en'))}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="{e(url)}">
  <meta property="og:image" content="{e(DOMAIN + image)}">
  <meta property="og:site_name" content="Weirui Chen 陈惟蕊">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="preload" href="{p}assets/fonts/inter-tight-latin.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="{p}assets/css/site.css">
  <script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
  <a class="skip" href="#main">{u("skip")}</a>
  <header class="site-header">
    <a class="logo" href="{p}index.html"><span class="logo-zh">陈惟蕊</span><span class="logo-en">Weirui Chen</span></a>
    <nav id="navigation" class="nav-links" {tr(aria_label=("主导航", "Main"))}>{nav}</nav>
    <div class="header-tools">
      <div class="lang" role="group" {tr(aria_label=("语言", "Language"))}>
        <button type="button" data-setlang="zh" lang="zh-CN" aria-label="中文">中</button><span aria-hidden="true">/</span><button type="button" data-setlang="en" lang="en" aria-label="English">EN</button>
      </div>
      <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="navigation" {tru("aria-label", "menu")}><span></span><span></span><span></span></button>
    </div>
  </header>
  <main id="main" tabindex="-1">
{body}
  </main>
  <footer class="site-footer">
    <div><span class="foot-name">陈惟蕊 Weirui Chen</span><span class="foot-meta">© <span id="year">2026</span> · {u("rights")}</span></div>
    <nav class="foot-links" {tr(aria_label=("页脚导航", "Footer"))}>{foot}</nav>
    <a href="#main" class="foot-top" data-top>{u("top")}</a>
  </footer>
  <div class="lightbox" id="lightbox" hidden role="dialog" aria-modal="true" {tr(aria_label=("图片查看器", "Image viewer"))}>
    <figure><img alt=""><figcaption></figcaption></figure>
    <button class="lb-btn lb-close" type="button" {tru("aria-label", "close")}>×</button>
    <button class="lb-btn lb-prev" type="button" {tr(aria_label=("上一张", "Previous image"))}>‹</button>
    <button class="lb-btn lb-next" type="button" {tr(aria_label=("下一张", "Next image"))}>›</button>
  </div>
  <script src="{p}assets/js/main.js"></script>
</body>
</html>
"""


# ---------- reusable fragments ----------
def card(w, i=0, hl=2):
    """One work in a grid, as a list item. hl = heading level of its title: 2 directly under the
    page's h1, 3 under a section's h2. The filter tags sit on the list item, so a filtered-out work
    leaves no empty grid cell."""
    im = w["images"][0]
    tags = " ".join(sorted({"all", w["cat"], w["series"]} - {""}))
    return f"""<li data-tags="{e(tags)}"><a class="card reveal" style="transition-delay:{(i % 4) * 60}ms" href="@/portfolio/{e(w['slug'])}.html">
      <div class="ph"><img src="@/{e(im['thumb'])}" {title_alt(w)} loading="lazy" width="{im['w']}" height="{im['h']}"></div>
      <div class="meta"><h{hl} class="card-t">{B(w['title'])}</h{hl}><span>{e(w['year'])}</span></div>
      <small>{B(w['medium'])}</small></a></li>"""


def grid(items):
    return '<ul class="grid plain" role="list">' + "".join(items) + "</ul>"


def rows(items, cls=""):
    """Index lists (exhibitions, texts, news) as real lists, one row per item."""
    c = f"list plain {cls}".strip()
    return f'<ul class="{c}" role="list">' + "".join(x if x.startswith("<li") else f"<li>{x}</li>" for x in items) + "</ul>"


def show_when(s):
    return e(s["year"])


def show_sort(s):
    return (s.get("start") or f'{s["year"]}-00', )


def show_row(s):
    m = s.get("slug") and M["shows"].get(s["slug"])
    dates = f" · {B(s['dates'])}" if s.get("dates") else ""
    end = f'<img class="thumb" src="@/{e(m["cover"])}"{wh(m["cover"])} alt="" loading="lazy">' if m and m["cover"] else ""
    inner = f'<span class="yr">{show_when(s)}</span><div><h3>{B(s["title"])}</h3><p>{place(s)}{dates}</p></div>{end}'
    tags = f'data-tags="all {e(s["type"])}"'
    if m and m["images"]:
        return f'<li {tags}><a class="row reveal" href="@/exhibitions/{e(s["slug"])}.html">{inner}</a></li>'
    return f'<li {tags}><div class="row reveal">{inner}</div></li>'


def text_langs(t):
    """The language(s) a text was originally published in (site.json texts[].lang). Texts are never
    translated on the site: a text published in one language shows in that language whichever
    language the visitor has chosen; a bilingual original keeps both, switched by 中 / EN."""
    return t.get("lang") or ["zh"]


HTML_LANG = {"zh": "zh-CN", "en": "en"}


def orig(t, field, tag="span", cls=""):
    """A text's own words (title, author, publication) in its original language(s) only."""
    langs = text_langs(t)
    if len(langs) > 1:
        return B(t[field], tag=tag, cls=cls)
    l = langs[0]
    c = f' class="{cls}"' if cls else ""
    return f'<{tag}{c} lang="{HTML_LANG[l]}">{e(t[field][l])}</{tag}>'


def orig_note(t):
    """"Original text: Chinese" line at the top of a criticism page, in the visitor's language."""
    langs = text_langs(t)
    names = {"zh": {"zh": "中文", "en": "英文"}, "en": {"zh": "Chinese", "en": "English"}}
    zh = "原文：" + "、".join(names["zh"][l] for l in langs)
    en = "Original text: " + " and ".join(names["en"][l] for l in langs)
    return f'<p class="orig-note">{B(zh, en)}</p>'


def lang_tag(langs):
    return '<span class="lang-tag">' + " / ".join(u("langZh" if l == "zh" else "langEn") for l in langs) + "</span>"


def text_row(t, hl=2):
    return f"""<a class="row reveal" href="@/criticism/{e(t['id'])}.html"><time datetime="{e(t['date'])}">{date(t['date'])}</time>
      <div>{orig(t, 'title', f'h{hl}')}<p>{orig(t, 'author')} · {orig(t, 'pub')}</p></div><span class="row-end">{lang_tag(text_langs(t))}<span class="arrow">→</span></span></a>"""


def news_row(n, hl=2):
    href = n.get("url") or (f"@/criticism/{n['text']}.html" if n.get("text") else "")
    ext = ' target="_blank" rel="noopener noreferrer"' if n.get("url") else ""
    who = f" · {e(n['author'])}" if n.get("author") else ""
    pr = "" if n.get("url") else f" · {u('printed')}"
    lg = n.get("lang") or "zh"
    # the headline stays in the language it was published in (no translated title)
    when = f'<time datetime="{e(n["date"])}">{date(n["date"])}</time>' if n.get("date") else "<span></span>"
    inner = f"""{when}<div><h{hl} lang="{'zh-CN' if lg == 'zh' else 'en'}">{e(L(n['title'], lg))}</h{hl}><p>{B(n['source'])}{who}{pr}</p></div>
      <span class="row-end">{lang_tag([lg])}<span class="arrow">{"↗" if n.get("url") else "→"}</span></span>"""
    return f'<a class="row reveal" href="{e(href)}"{ext}>{inner}</a>' if href else f'<div class="row reveal">{inner}</div>'


def essay_fig(f, title):
    """A photo inside an essay, with the caption from the original article (if it had one; line
    breaks kept). "href" links the caption to the work's page; "portrait" shows it smaller.
    Click the photo to enlarge it (lightbox)."""
    cap = f.get("cap") or ""
    capx = e(cap).replace("\n", "<br>")
    if cap and f.get("href"):
        capx = f'<a href="@/{e(f["href"])}">{capx}</a>'
    cls = "fig portrait" if f.get("portrait") else "fig"
    return (f'<figure class="{cls}" data-zoom="@/{e(f["src"])}" data-cap="{e(cap.split(chr(10))[0] or title)}">'
            f'<img src="@/{e(f["src"])}"{wh(f["src"])} alt="{e(f.get("alt") or cap)}" sizes="(max-width:720px) 90vw, 680px" loading="lazy">'
            + (f"<figcaption>{capx}</figcaption>" if cap else "") + "</figure>")


def essay_figs(figs, title):
    """Figures for one spot, in order; neighbours marked "grid" share a two-column grid."""
    out, run = [], []
    for f in list(figs) + [None]:
        if f and f.get("grid"):
            run.append(essay_fig(f, title))
            continue
        if run:
            out.append('<div class="fig-grid">' + "".join(run) + "</div>")
            run = []
        if f:
            out.append(essay_fig(f, title))
    return "".join(out)


def blocks(arr, figs=(), title=""):
    """Essay text: ["h", ...] section heading, ["h3", ...] sub-heading, ["p", ...] paragraph,
    ["dl", [[label, value], ...]] facts list (venue, dates). figs (site.json texts[].figures[lang])
    are placed before the block whose text equals their "before"; "start" = before the first
    block, "end" = after the last."""
    texts = {t for _, t in arr if isinstance(t, str)}
    for f in figs:
        if f["before"] not in ("start", "end") and f["before"] not in texts:
            raise SystemExit(f'figure {f["src"]}: no paragraph or heading "{f["before"]}" in the essay text')
    at = lambda key: essay_figs([f for f in figs if f["before"] == key], title)
    out = [at("start")]
    for k, t in arr:
        if isinstance(t, str):
            out.append(at(t))
        if k == "dl":
            out.append('<dl class="essay-facts">' + "".join(f"<dt>{e(a)}</dt><dd>{e(b)}</dd>" for a, b in t) + "</dl>")
        elif k == "h":
            out.append(f"<h2>{e(t)}</h2>")
        elif k == "h3":
            out.append(f"<h3>{e(t)}</h3>")
        else:
            out.append(f"<p>{e(t)}</p>")
    out.append(at("end"))
    return "".join(out)


def head(title_key, extra=""):
    return f'<div class="page-head"><h1>{u(title_key)}</h1>{extra}</div>'


def filter_nav(keys, counts):
    return f'<nav class="filters" {tr(aria_label=("按系列筛选", "Filter by series"))}>' + "".join(
        f'<a href="#{k}" data-filter="{k}"{" aria-current=\"true\"" if k == "all" else ""}>{u(k)}<sup>{counts[k]}</sup></a>' for k in keys) + "</nav>"


# ---------- pages ----------
pages = {}

# home
hero = [WORK[s] for s in S["hero"] if s in WORK]
cur = SHOW.get(S["currentShow"])
cm = cur and M["shows"].get(cur["slug"])
cur_img = cm and next((i for i in cm["images"] if not i["poster"]), cm["images"][0])
texts_sorted = sorted(S["texts"], key=lambda t: t["date"], reverse=True)
news_sorted = sorted([n for n in S["news"] if n["date"]], key=lambda n: n["date"], reverse=True)
# Version B home: version A's full-width slideshow (site.json "hero"), then a three-column
# "wall" of featured works ("homeWorks") that float in as they scroll into view, then a slim
# exhibitions strip: every show with "start"/"end" dates that is on view or opening soon, or,
# when none is, the "currentShow" as the most recent one. The status line (recent / now on
# view / opening soon + countdown) is set at build time and refreshed live in main.js.
# Works already in the slideshow are left out of the wall, so nothing shows twice.
wall_works = [WORK[s] for s in S["homeWorks"] if s in WORK and s not in S["hero"]]


def show_status(s, today):
    if not (s.get("start") and s.get("end")):
        return "recent", None
    start, end = date_cls.fromisoformat(s["start"]), date_cls.fromisoformat(s["end"])
    if today < start:
        return "soon", (start - today).days
    if today <= end:
        return "now", (end - today).days  # 0 = last day
    return "recent", None


def wall_tile(w, d):
    im = w["images"][0]
    return f"""<a class="w-tile reveal" href="@/portfolio/{e(w['slug'])}.html" style="--d:{d}ms">
          <span class="w-ph"><img src="@/{e(im['thumb'])}" {srcset(im)} sizes="(max-width:600px) 50vw, 34vw" width="{im['w']}" height="{im['h']}" {title_alt(w)} loading="lazy"></span>
          <div class="w-cap"><h3 class="wc-title">{B(w['title'])}, {e(w['year'])}</h3><span class="wc-meta">{B(w['medium'])}<br>{B(w['size'])}</span></div>
        </a>"""


def show_line(s):
    st, n = show_status(s, date_cls.today())
    tpl = " ".join(f'data-{k}-{l}="{e(UI[l][k])}"' for k in ("opensIn", "closesIn", "lastDay") for l in ("zh", "en"))
    states = "".join(f'<span data-s="{k}"{"" if k == st else " hidden"}>{u(key)}</span>'
                     for k, key in (("recent", "recent"), ("now", "onView"), ("soon", "upcoming")))
    count = ""
    if n is not None:
        key = "opensIn" if st == "soon" else ("closesIn" if n else "lastDay")
        count = B({l: UI[l][key].replace("{n}", str(n)) for l in ("zh", "en")})
    sm = M["shows"].get(s["slug"])
    img = sm and sm["images"] and next((i for i in sm["images"] if not i["poster"]), sm["images"][0])
    ph = f'<span class="sl-ph"><img src="@/{e(img.get("thumb") or img["src"])}" width="{img["w"]}" height="{img["h"]}" alt="" loading="lazy"></span>' if img else '<span class="sl-ph"></span>'
    return f"""<a class="show-line" href="@/exhibitions/{e(s['slug'])}.html" data-status="{st}" data-start="{e(s.get('start', ''))}" data-end="{e(s.get('end', ''))}" {tpl}>
          {ph}
          <div class="sl-text">
          <span class="wl-status">{states}<span class="wl-count"{"" if count else " hidden"}>{count}</span></span>
          <h3 class="sl-title">{B(s['title'])}</h3>
          <span class="sl-meta">{place(s)}{"<br>" + B(s["dates"]) if s.get("dates") else ""}</span>
          </div>
          <span class="sl-go" aria-hidden="true">→</span>
        </a>"""


live_shows = [x for x in SHOWS if x.get("slug") and show_status(x, date_cls.today())[0] in ("now", "soon")]
strip_shows = live_shows or ([cur] if cur else [])

# Balance the three columns: each work goes to the currently shortest column (by image
# height at equal width).
# Many orderings of the list are tried (first work fixed, same result every build) and the one whose
# columns end closest in height is kept.
import random


def fill3(order):
    cs, hs = [[], [], []], [0.0, 0.0, 0.0]
    for w in order:
        k = hs.index(min(hs))
        cs[k].append(w)
        hs[k] += w["images"][0]["h"] / w["images"][0]["w"] + 0.03
    return max(hs) - min(hs), cs


_rng = random.Random(7)
_cands = [wall_works] + [wall_works[:1] + _rng.sample(wall_works[1:], len(wall_works) - 1) for _ in range(4000)] if wall_works else [[]]
cols = min((fill3(o) for o in _cands), key=lambda r: r[0])[1]
# Phones get their own two-column wall. There each caption (title and year only) sits under its
# photo (about a quarter of a column width tall), so every split of the works into two columns is tried and
# the one whose columns end closest in height wins; works keep their list order in each column.
ratio = lambda w: w["images"][0]["h"] / w["images"][0]["w"] + 0.25
best = min(range(1 << len(wall_works)), key=lambda m: abs(sum(ratio(w) * (1 if m >> i & 1 else -1) for i, w in enumerate(wall_works))))
cols2 = [[w for i, w in enumerate(wall_works) if not best >> i & 1], [w for i, w in enumerate(wall_works) if best >> i & 1]]
wall_cols = lambda cs: f'<h2 class="vh">{B("精选作品", "Selected works")}</h2>' + "".join('<div class="w-col">' + "".join(wall_tile(w, k * 120) for w in col) + "</div>" for k, col in enumerate(cs))
wall_html = wall_cols(cols)
wall2_html = wall_cols(cols2)

pages["index.html"] = ("", None, f"""
    <h1 class="vh">{B(S["name"])}</h1>
    <section class="hero" {tr(aria_roledescription=("轮播", "carousel"), aria_label=(UI["zh"]["featured"], UI["en"]["featured"]))}>
      <div class="stage">
        <div class="track" tabindex="0" {tr(aria_label=("精选作品，可用左右方向键切换", "Featured works, use the left and right arrow keys to change slides"))}>{"".join(f'''
          <figure class="slide" role="group" {tr(aria_roledescription=("幻灯片", "slide"), aria_label=(f"第 {i + 1} 张，共 {len(hero)} 张", f"{i + 1} of {len(hero)}"))}><a href="@/portfolio/{e(w['slug'])}.html"><img src="@/{e(w['images'][0]['src'])}" {srcset(w['images'][0])} sizes="min(100vw, {round(82 * w['images'][0]['w'] / w['images'][0]['h'])}vh)" width="{w['images'][0]['w']}" height="{w['images'][0]['h']}" {title_alt(w)} {'loading="lazy"' if i else 'fetchpriority="high"'}></a></figure>''' for i, w in enumerate(hero))}
        </div>
        <button type="button" class="hero-arrow prev" {tr(aria_label=("上一张", "Previous slide"))}><svg viewBox="0 0 12 24" aria-hidden="true"><path d="M10 2 2 12l8 10"/></svg></button>
        <button type="button" class="hero-arrow next" {tr(aria_label=("下一张", "Next slide"))}><svg viewBox="0 0 12 24" aria-hidden="true"><path d="m2 2 8 10-8 10"/></svg></button>
        <div class="dots">{"".join(f'<button type="button" {tr(aria_label=(f"第 {i + 1} 张", f"Slide {i + 1}"))}></button>' for i in range(len(hero)))}</div>
      </div>
      <div class="hero-bar">
        <div class="hero-caps" aria-live="off">{"".join(f'<p class="hero-cap"{"" if i == 0 else " hidden"}><strong>{B(w["title"])}, {e(w["year"])}</strong><span>{B(w["medium"])}</span><span>{B(w["size"])}</span></p>' for i, w in enumerate(hero))}</div>
      </div>
    </section>
    <section class="wall wall-3" aria-label="{e(UI['zh']['works'])} / {e(UI['en']['works'])}">
      {wall_html}
    </section>
    <section class="wall wall-2" aria-label="{e(UI['zh']['works'])} / {e(UI['en']['works'])}">
      {wall2_html}
    </section>
    <nav class="wall-more" {tr(aria_label=("更多作品", "More works"))}>
      <a class="more" href="@/portfolio.html">{u("viewAllWorks")} →</a>
    </nav>
    {f'''<section class="show-strip" aria-label="{e(UI['zh']['exhibitions'])} / {e(UI['en']['exhibitions'])}">
      <div class="ss-head"><h2>{u("exhibitions")}</h2><a class="more" href="@/exhibitions.html">{u("viewAll")} →</a></div>
      {"".join(show_line(x) for x in strip_shows)}
    </section>''' if strip_shows else ""}""")

# about
c = S["contact"]
cv_row = lambda y, t: f'<div class="row"><span class="yr">{e(y)}</span><p>{t}</p></div>'
def cv_show(s):
    t = B(s["title"])
    if s.get("slug") and M["shows"].get(s["slug"], {}).get("images"):
        t = f'<a href="@/exhibitions/{e(s["slug"])}.html">{t}</a>'
    return cv_row(s["year"], f'{t}<span class="mute">{B("，", ", ")}{place(s)}</span>')
contact = [x for x in [c.get("email") and f'<a href="mailto:{e(c["email"])}">{e(c["email"])}</a>',
                       c.get("instagram") and f'<a href="https://www.instagram.com/{e(c["instagram"])}" target="_blank" rel="noopener noreferrer">Instagram @{e(c["instagram"])}</a>',
                       c.get("wechat") and f'WeChat {e(c["wechat"])}'] if x]
pages["about.html"] = ("about", {"zh": UI["zh"]["about"], "en": UI["en"]["about"]}, f"""
    <section class="band"><div class="wrap about">
      <figure class="reveal"><img src="@/assets/img/about/portrait.jpg"{wh("assets/img/about/portrait.jpg")} {tr(alt=("陈惟蕊肖像", "Portrait of Weirui Chen"))}></figure>
      <div>
        <div class="page-head"><h1>{B(S['name'])}</h1></div>
        <div class="bio reveal"><div class="zh">{"".join(f"<p>{e(p)}</p>" for p in S['bio']['zh'])}</div><div class="en">{"".join(f"<p>{e(p)}</p>" for p in S['bio']['en'])}</div></div>
        <div class="cv" id="cv">
          <h2>{u("education")}</h2>{"".join(cv_row(x["year"], B(x)) for x in S["education"])}
          <h2>{u("soloShows")}</h2>{"".join(cv_show(s) for s in SHOWS if s["type"] == "solo")}
          <h2>{u("groupShows")}</h2>{"".join(cv_show(s) for s in SHOWS if s["type"] == "group")}
          <h2>{u("books")}</h2>{"".join(cv_row(x["year"], B(x)) for x in S["books"])}
          <h2>{u("collections")}</h2>{"".join(cv_row("", B(x)) for x in S["collections"])}
          {f'<h2>{u("contact")}</h2>' + "".join(cv_row("", x) for x in contact) if contact else ""}
        </div>
      </div>
    </div></section>""")

# portfolio (list) + one page per artwork
counts = {k: sum(in_filter(w, k) for w in WORKS) for k in FILTERS}
pages["portfolio.html"] = ("works", {"zh": UI["zh"]["works"], "en": UI["en"]["works"]}, f"""
    <section class="band"><div class="wrap" data-filterable>
      {head("works", filter_nav(FILTERS, counts))}
      {grid(card(w, i) for i, w in enumerate(WORKS))}
    </div></section>""")

for i, w in enumerate(WORKS):
    prev, nxt = WORKS[i - 1], WORKS[(i + 1) % len(WORKS)]
    rel = [x for x in WORKS if x is not w and series_key(x) == series_key(w)][:4]
    facts = [("year", B(w["year"])), ("size", B(w["size"])), ("medium", B(w["medium"])), ("series", u(series_key(w)))]
    plates = "".join(f"""
          <figure class="plate" data-zoom="@/{e(im['src'])}" data-cap="{e(w['title']['zh'])} · {e(w['title']['en'])}">
            <img src="@/{e(im['src'])}" {title_alt(w, (' — ' + UI['zh']['details'], ' — ' + UI['en']['details']) if im['detail'] else ('', ''))} sizes="(max-width:900px) min(90vw, {round(90 * im['w'] / im['h'])}vh), min(800px, 60vw, {round(90 * im['w'] / im['h'])}vh)" width="{im['w']}" height="{im['h']}" style="--r:{im['w'] / im['h']:.4f}"{' loading="lazy"' if k else ''}>
            {f'<figcaption>{u("details")}</figcaption>' if im['detail'] else ''}
          </figure>""" for k, im in enumerate(w["images"]))
    pages[f"portfolio/{w['slug']}.html"] = ("works", w["title"], f"""
    <section class="band"><div class="wrap">
      <p class="kicker crumbs crumbs-top"><a href="@/portfolio.html">← {u("works")}</a></p>
      <div class="work">
        <div class="plates">{plates}</div>
        <div class="label">
          <p class="kicker crumbs crumbs-side"><a href="@/portfolio.html">← {u("works")}</a></p>
          <p class="kicker"><a href="@/portfolio.html#{e(series_key(w))}">{u(series_key(w))}</a></p>
          <h1>{B(w['title'])}</h1>
          <dl class="facts">{"".join(f"<dt>{u(k)}</dt><dd>{v}</dd>" for k, v in facts if v)}</dl>
          <nav class="pager" {tr(aria_label=("上一件和下一件作品", "Previous and next work"))}>
            <a href="@/portfolio/{e(prev['slug'])}.html"><span>← {u("prev")}</span><span class="pg-t">{B(prev['title'])}</span></a>
            <a href="@/portfolio/{e(nxt['slug'])}.html"><span>{u("next")} →</span><span class="pg-t">{B(nxt['title'])}</span></a>
          </nav>
        </div>
      </div>
      {f'''<hr class="rule spaced"><div class="page-head"><h2 class="sec">{u("moreSeries")}</h2></div>
      {grid(card(x, j, 3) for j, x in enumerate(rel))}''' if rel else ""}
    </div></section>""", None, w["images"][0]["src"])

# exhibitions
# Solo and group shows in separate sections, each newest first.
ex_secs = "".join(f"""
      <section class="ex-sec"><h2 class="sec line">{u(key)}</h2>
        {rows((show_row(s) for s in sorted((x for x in SHOWS if x["type"] == kind), key=show_sort, reverse=True)), "bare")}
      </section>""" for kind, key in (("solo", "soloShows"), ("group", "groupShows")))
pages["exhibitions.html"] = ("exhibitions", {"zh": UI["zh"]["exhibitions"], "en": UI["en"]["exhibitions"]}, f"""
    <section class="band"><div class="wrap">
      {head("exhibitions")}{ex_secs}
    </div></section>""")

def split_columns(ims, n=3):
    """Cut the photos, in order, into n columns as even in height as possible. Done here rather than with
    CSS `columns`, which the browser re-balances while the page is in use, making photos jump."""
    hs = [im["h"] / im["w"] + .04 for im in ims]  # .04 = the gap below a photo, relative to its width
    n = min(n, len(ims))
    cuts = min(combinations(range(1, len(ims)), n - 1),
               key=lambda c: sum(sum(hs[a:b]) ** 2 for a, b in zip((0, *c), (*c, len(ims)))))
    return [ims[a:b] for a, b in zip((0, *cuts), (*cuts, len(ims)))]


for slug, s in SHOW.items():
    m = M["shows"].get(slug)
    if not m or not m["images"]:
        continue
    press = [n for pid in s.get("press", []) for n in S["news"] if n["id"] == pid]
    fig = lambda im: f"""<figure class="reveal" data-zoom="@/{e(im['src'])}" data-cap="{e(s['title']['zh'])} · {e(s['title']['en'])}"><img src="@/{e(im['src'])}" {tr(alt=(s['title']['zh'] + ('，海报' if im['poster'] else '，展览现场'), s['title']['en'] + (' — poster' if im['poster'] else ' — installation view')))} loading="lazy" sizes="(max-width:640px) 90vw, min(400px, 30vw)" width="{im['w']}" height="{im['h']}"></figure>"""
    figs = "".join(f'<div class="m-col">{"".join(map(fig, col))}</div>' for col in split_columns(m["images"]))
    pages[f"exhibitions/{slug}.html"] = ("exhibitions", s["title"], f"""
    <section class="band"><div class="wrap">
      <p class="kicker crumbs"><a href="@/exhibitions.html">← {u("exhibitions")}</a></p>
      <div class="show-head">
        <div><p class="kicker">{u(s['type'])} · {show_when(s)}</p><h1>{B(s['title'])}</h1>
          <p class="mute">{place(s)}{"<br>" + B(s['dates']) if s.get('dates') else ""}</p></div>
        <div>{B(s['text'], tag='p', cls='lede') if s.get('text') else ""}
          {f'<p><a class="more" href="@/criticism/{e(s["textLink"])}.html">{u("read")} →</a></p>' if s.get('textLink') else ""}
          {rows((news_row(n) for n in press), "after") if press else ""}</div>
      </div>
      <div class="masonry">{figs}</div>
    </div></section>""", None, m["images"][0]["src"])

# criticism
pages["criticism.html"] = ("texts", {"zh": UI["zh"]["texts"], "en": UI["en"]["texts"]}, f"""
    <section class="band"><div class="wrap">
      {head("texts")}
      {rows(text_row(t) for t in texts_sorted)}
    </div></section>""")

for t in S["texts"]:
    langs = text_langs(t)
    def body(lang):
        full = TX.get(t["id"], {}).get(lang)
        if not full:
            raise SystemExit(f'{t["id"]}: no {lang} text in content/texts.json, but site.json says it was published in {lang}')
        return blocks(full, (t.get("figures") or {}).get(lang, ()), t["title"][lang])
    if len(langs) > 1:  # bilingual original: both, switched by 中 / EN
        text = "".join(f'<div class="{l}" lang="{HTML_LANG[l]}">{body(l)}</div>' for l in langs)
    else:  # one original language: shown as is, whatever language the visitor picked
        text = f'<div lang="{HTML_LANG[langs[0]]}">{body(langs[0])}</div>'
    title = t["title"] if len(langs) > 1 else {"zh": t["title"][langs[0]], "en": t["title"][langs[0]]}
    pages[f"criticism/{t['id']}.html"] = ("texts", title, f"""
    <section class="band"><article class="essay">
      <p class="kicker crumbs"><a href="@/criticism.html">← {u("texts")}</a></p>
      <header>{orig_note(t)}<p class="kicker">{orig(t, 'pub')} · <time datetime="{e(t['date'])}">{date(t['date'])}</time></p>{orig(t, 'title', 'h1')}{orig(t, 'subtitle', 'p', 'subtitle') if t.get('subtitle') else ''}
        <p class="mute">{u("by")} {orig(t, 'author')}</p></header>
      {f'<figure class="cover" data-zoom="@/{e(t["cover"])}" data-cap="{e(t["title"][langs[0]])}"><img src="@/{e(t["cover"])}"{wh(t["cover"])} alt=""></figure>' if t.get('cover') and not t.get('figures') else ""}
      {text}
    </article></section>""", None, t.get("cover") or "assets/img/works/rebirth-01.jpg")

# news
clip = next((n for n in S["news"] if n.get("image")), None)
pages["news.html"] = ("news", {"zh": UI["zh"]["news"], "en": UI["en"]["news"]}, f"""
    <section class="band"><div class="wrap">
      {head("news")}
      {rows(news_row(n) for n in sorted(S["news"], key=lambda n: n["date"] or "", reverse=True))}
      {f'''<div class="clip reveal">
        <figure data-zoom="@/{e(clip["image"])}" data-cap="{e(clip["source"]["zh"])} {e(clip["source"]["en"])}"><img src="@/{e(clip["image"])}"{wh(clip["image"])} {tr(alt=(f'{clip["source"]["zh"]}版面', f'Page from {clip["source"]["en"]}'))} loading="lazy"></figure>
        <div><p class="kicker">{B(clip["source"])} · <time datetime="{e(clip["date"])}">{date(clip["date"])}</time></p><h2 class="clip-title">{e(L(clip["title"], clip.get("lang") or "zh"))}</h2>
          {f'<a class="more" href="@/criticism/{e(clip["text"])}.html">{u("read")} →</a>' if clip.get("text") else ""}</div>
      </div>''' if clip else ""}
    </div></section>""")

# ---------- write ----------
for sub in ["portfolio", "exhibitions", "criticism", "artworks"]:
    d = ROOT / sub
    d.mkdir(exist_ok=True)
    for old in d.glob("*.html"):
        old.unlink()
for path, (active, title, body, *rest) in pages.items():
    html = page(path, active, title, body, *(rest[:1] or [None]), *(rest[1:2] or []))
    (ROOT / path).write_text(short_links(html), "utf-8")

# Artwork pages used to live at /artworks/<slug>; forward old links to /portfolio/<slug>.
for w in WORKS:
    new = f"portfolio/{e(w['slug'])}"
    (ROOT / "artworks" / f"{w['slug']}.html").write_text(f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{e(L(w['title'], 'zh'))} | 陈惟蕊 Weirui Chen</title>
  <link rel="canonical" href="{e(DOMAIN)}{new}">
  <meta http-equiv="refresh" content="0; url=../{new}">
</head>
<body><p><a href="../{new}">{e(L(w['title'], 'zh'))} · {e(L(w['title'], 'en'))}</a></p></body>
</html>
""", "utf-8")

urls = "".join(f"  <url><loc>{DOMAIN}{public_path(p)}</loc></url>\n" for p in pages)
(ROOT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n', "utf-8")
print(f"wrote {len(pages)} pages")

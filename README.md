# Chen Weirui 陈惟蕊 — artist site template

Static HTML site: one real page per section, artwork, exhibition and essay. No server code; upload the folder to any static host.

## Open in VS Code
Unzip, then File → Open Folder… and pick `weiruichen-site`. To preview, open `index.html` in a browser, or install the **Live Server** extension and click "Go Live". No npm install or build step is needed to view or host it.

## Pages
- `index.html` home · `about.html` 关于 / About (bio + CV) · `portfolio.html` 作品 / Portfolio (all works, filter by series)
- `artworks/<slug>.html` one page per artwork · `exhibitions.html` + `exhibitions/<slug>.html` · `criticism.html` + `criticism/<id>.html` 艺评 · `news.html` 新闻

Navigation: a top bar on laptops, a ☰ icon menu on phones. 中 / EN switch in the bar; the choice is remembered.

## Editing
Pages are generated, so edit the content files and rebuild instead of hand-editing HTML:
- `content/site.json` — all Chinese/English words: nav labels, bio, CV, exhibitions, criticism list, news, homepage picks, contact
- `content/media.json` — works + exhibition images (from `tools/build_media.py`)
- `content/texts.json` — essay text (from `tools/build_texts.py`)

Then run: `python3 tools/build_site.py` (rewrites every .html and sitemap.xml).

### Adding a work
1. Put the image in `weiruichenstudio.com/1.作品/…` named `《标题》-尺寸-材料- 年份.jpg` (close-ups: `《标题》（局部1）-材料- 年份.jpg`).
2. Add its English title to `TITLES` in `tools/build_media.py` (new materials to `MEDIA_EN`).
3. `python3 tools/build_media.py /path/to/weiruichenstudio.com .` then `python3 tools/build_site.py`.

### Adding an exhibition
Add the folder under `2.展览/个展` or `群展`, map it in `SHOWS` in `build_media.py`, re-run it, add an entry with the same `slug` to `shows` in `content/site.json`, then rebuild.

Styling is all in `assets/css/site.css`; behaviour (language, menu, slideshow, lightbox, filters) in `assets/js/main.js`.

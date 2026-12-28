# Chen Weirui 陈惟蕊 — artist site template

Static HTML site: one real page per section, artwork, exhibition and essay. No server code. Links have no `.html` (`/about`, not `/about.html`), so the host must serve `about.html` at `/about`; GitHub Pages, where the site is hosted, does this automatically.

## Open in VS Code
Unzip, then File → Open Folder… and pick `weiruichen-site`. To preview, run `python3 tools/serve.py` and open http://localhost:8765/. Opening `index.html` directly or using Live Server shows the page, but links to other pages will not work. No npm install or build step is needed to view or host it.

## Pages
- `index.html` home · `about.html` 关于 / About (bio + CV) · `portfolio.html` 作品 / Portfolio (all works, filter by series)
- `portfolio/<slug>.html` one page per artwork (`artworks/<slug>.html` only forwards old links there) · `exhibitions.html` + `exhibitions/<slug>.html` · `criticism.html` + `criticism/<id>.html` 艺评 · `news.html` 新闻

Navigation: a top bar on laptops, an arrow (⌄) menu on phones. 中 / EN switch in the bar; the choice is remembered.

## Editing
Pages are generated, so edit the content files and rebuild instead of hand-editing HTML:
- `content/site.json` — all Chinese/English words: nav labels, bio, CV, exhibitions, criticism list, news, homepage picks, contact
- `content/media.json` — works + exhibition images (from `tools/build_media.py`)
- `content/texts.json` — essay text. `void-flame` and `fire-and-ash` come from `tools/build_texts.py`; `flames-to-dust` was typed in from the exhibition PDF (re-running the tool keeps it). Blocks: `h` heading, `h3` sub-heading, `p` paragraph, `dl` venue/dates list
- Criticism is never translated: `lang` on each text in `content/site.json` lists the language(s) it was published in (`["zh"]`, or `["en", "zh"]` for a bilingual original). A one-language text shows in that language whatever 中 / EN is set to, with an "Original text: …" line at the top; give it a title, author and publication in that language only.
- Photos inside an essay: `figures` on the text's entry in `content/site.json`, per language — each placed `before` a paragraph/heading (exact text), or at `start` / `end`; optional `cap`, `href`, `grid` (side by side)

Then run: `python3 tools/build_site.py` (rewrites every .html and sitemap.xml).

### Adding a work
1. Put the image in `weiruichenstudio.com/1.作品/…` named `《标题》-尺寸-材料- 年份.jpg` (close-ups: `《标题》（局部1）-材料- 年份.jpg`).
2. Add its English title to `TITLES` in `tools/build_media.py` (new materials to `MEDIA_EN`).
3. `python3 tools/build_media.py /path/to/weiruichenstudio.com .` then `python3 tools/build_site.py`.

Step 3 also makes smaller WebP copies of each photo (`tools/build_webp.py`), which the pages load first; the JPEGs are the fallback and the click-to-enlarge view. If you replace a JPEG by hand, run `python3 tools/build_webp.py` and then `python3 tools/build_site.py`.

### Adding an exhibition
Add the folder under `2.展览/个展` or `群展`, map it in `SHOWS` in `build_media.py`, re-run it, add an entry with the same `slug` to `shows` in `content/site.json`, then rebuild.

### Accessibility conventions (kept by the build)
- One `h1` per page, headings in order (h1 → h2 → h3); the home page has a visually hidden `h1` and section headings (class `vh`).
- Works, exhibitions, texts and news are real lists (`ul.plain`); dates are `<time datetime>`.
- Labels and alt text are written in both languages as `data-zh-…` / `data-en-…` (`tr()` in `build_site.py`); `main.js` switches them with the language, so screen readers hear one language.
- Every image has `width`/`height`; slideshow and wall images have a `srcset` with their real widths.
- The slideshow pauses while it has keyboard focus, does not auto-play under reduced motion, and only announces captions when it is not auto-playing.

Styling is all in `assets/css/site.css`; behaviour (language, menu, slideshow, lightbox, filters) in `assets/js/main.js`.

## Before publishing

### Footer: required
- [ ] **Contact details**: fill in `contact` in `content/site.json` (`email`, `instagram`, `wechat`). All three are empty, so the site currently offers no way to get in touch. The footer and About page pick them up automatically. Prefer a studio address on the domain (e.g. `studio@chenweiruistudio.com`). WeChat is shown on the About page only; for Chinese visitors consider a WeChat ID or QR code in the footer too.
- [ ] **Image copyright line**: make "All rights reserved" explicit, e.g. "All images © Chen Weirui. Reproduction without permission is prohibited. / 本网站所有图片版权归陈惟蕊所有，未经许可不得转载".
- [ ] **Photo credits**: credit the photographers of installation views and artwork photos (footer or exhibition pages); often a contractual requirement.

### Footer: depends on hosting and audience
- [ ] **ICP备案号**: legally required, with a link to beian.miit.gov.cn, *only* if hosted on servers in mainland China. Not needed when hosted abroad (Cloudflare Pages, Netlify), though loading in China may then be slow or unreliable. Decide before launch.
- [ ] **Privacy notice**: the site has no cookies, analytics or third-party requests (Inter Tight is served from `assets/fonts`; Chinese uses the visitor's system font). Adding analytics later needs a privacy policy and possibly a cookie banner.
- [ ] **Impressum**: only if the studio is based in Germany or Austria.

### Footer: nice to have
- [ ] Other channels common for Chinese artists: Xiaohongshu (小红书), Weibo, WeChat official account.
- [ ] Representation and enquiries: "For enquiries about works, contact…", or the representing gallery.
- [ ] Newsletter signup for exhibition announcements (needs an external service such as Mailchimp or Buttondown).
- [ ] Site credit ("Website by …").

### Elsewhere on the site
- [ ] **Favicon**: there is none yet; browsers show a blank tab icon.
- [ ] **404 page**: add a `404.html` ("page not found"); most hosts serve it automatically.
- [x] **Domain**: the live domain is `https://www.chenweiruistudio.com/`. Canonical links and `sitemap.xml` use `domain` from `content/site.json`; `robots.txt` has the same domain typed in by hand. If it changes, update both places and rebuild.

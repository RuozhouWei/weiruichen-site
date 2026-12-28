#!/usr/bin/env python3
"""Make the smaller WebP copies of every photo (faster on slow connections, e.g. mainland China).

Usage:  python3 tools/build_webp.py        (build_media.py also runs this at the end)

For each JPEG under assets/img it writes, next to it:
  <name>.webp        same pixel size
  <name>-1200.webp   1200px wide  (only if the JPEG is clearly wider than that)
  <name>-800.webp    800px wide   (only if there is no <name>-t.jpg thumbnail to do that job)
The JPEGs stay: they are the fallback for old browsers and the full-size view.
Files already up to date are skipped. build_site.py puts whatever exists into the pages.
"""
import io, os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
WIDTHS = (1200, 800)


def encode(im, limit=None):
    """WebP bytes at quality 80, stepping down a little if that would be no smaller than the JPEG."""
    for q in (80, 75, 70):
        buf = io.BytesIO()
        im.save(buf, "WEBP", quality=q, method=5, icc_profile=im.info.get("icc_profile"))
        if limit is None or buf.tell() < limit * .95:
            break
    return buf.getvalue()


def convert(jpg):
    is_thumb = jpg.stem.endswith("-t")
    with Image.open(jpg) as src:
        w, h = src.size
        todo = [(jpg.with_suffix(".webp"), w)]
        if not is_thumb:
            has_thumb = jpg.with_name(f"{jpg.stem}-t.jpg").exists()
            todo += [(jpg.with_name(f"{jpg.stem}-{n}.webp"), n) for n in WIDTHS
                     if w >= n * 1.1 and not (n == 800 and has_thumb)]
        todo = [(p, n) for p, n in todo if not (p.exists() and p.stat().st_mtime >= jpg.stat().st_mtime)]
        if not todo:
            return 0
        im = src.convert("RGB")
        im.info["icc_profile"] = src.info.get("icc_profile")
        for path, n in todo:
            small = im if n == w else im.resize((n, round(h * n / w)), Image.LANCZOS)
            small.info["icc_profile"] = src.info.get("icc_profile")
            path.write_bytes(encode(small, jpg.stat().st_size if n == w else None))
    return len(todo)


def main():
    jpgs = sorted((ROOT / "assets/img").rglob("*.jpg"))
    with ProcessPoolExecutor(max(1, min(4, (os.cpu_count() or 2) // 2))) as ex:
        print(f"{sum(ex.map(convert, jpgs))} WebP files written for {len(jpgs)} photos")


if __name__ == "__main__":
    main()

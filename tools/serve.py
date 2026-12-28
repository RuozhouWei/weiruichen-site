#!/usr/bin/env python3
"""Preview the site locally with the same short addresses as the live site.

Usage:  python3 tools/serve.py [port]          (default 8765, run from anywhere)

Like GitHub Pages, /about serves about.html, and /exhibitions serves
exhibitions.html even though an exhibitions/ folder exists.
"""
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class Handler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        found = super().translate_path(path)
        if not found.endswith("/") and not Path(found).is_file() and Path(found + ".html").is_file():
            return found + ".html"
        return found

    def list_directory(self, path):  # the live site does not list folders
        self.send_error(404, "File not found")


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"Preview: http://localhost:{port}/  (Ctrl+C to stop)", flush=True)
    try:
        ThreadingHTTPServer(("127.0.0.1", port), partial(Handler, directory=str(ROOT))).serve_forever()
    except KeyboardInterrupt:
        pass

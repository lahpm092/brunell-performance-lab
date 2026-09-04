"""Stdlib server for the brunell lab: web/ at root, store/ under /store.

Range requests are honoured (ported from the fight lab) because the clips are
scrubbed hard; a video element that cannot byte-range cannot seek. JSON is
served no-store so a running pipeline is always seen fresh; media gets a
day of max-age. Port 8341 — the other labs keep 8340 and below.
"""
import argparse
import mimetypes
import os
import re
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
STORE = ROOT / "store"

RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)")

# macOS python sometimes guesses text/plain for .js; modules refuse that.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("application/json", ".json")
mimetypes.add_type("video/mp4", ".mp4")

MEDIA_EXT = {".mp4", ".webm", ".jpg", ".jpeg", ".png", ".gif", ".woff2"}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def resolve(self):
        path = self.path.split("?", 1)[0]
        if path.startswith("/store/"):
            f = (STORE / path[7:]).resolve()
            if not str(f).startswith(str(STORE)):
                return None
        else:
            rel = path.lstrip("/") or "index.html"
            f = (WEB / rel).resolve()
            if not str(f).startswith(str(WEB)):
                return None
        if f.is_dir():
            f = f / "index.html"
        return f if f.is_file() else None

    def cache_header(self, f):
        ext = f.suffix.lower()
        if ext == ".json":
            return "no-store"
        if ext in MEDIA_EXT:
            return "public, max-age=86400"
        return "no-cache"

    def send_file(self, f, head_only=False):
        size = f.stat().st_size
        ctype = mimetypes.guess_type(str(f))[0] or "application/octet-stream"
        rng = self.headers.get("Range")
        start, end = 0, size - 1
        status = 200
        if rng:
            m = RANGE_RE.match(rng)
            if m:
                if m.group(1):
                    start = int(m.group(1))
                    if m.group(2):
                        end = min(int(m.group(2)), size - 1)
                elif m.group(2):
                    start = max(size - int(m.group(2)), 0)
                if start > end or start >= size:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                status = 206
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", self.cache_header(f))
        self.send_header("Content-Length", str(end - start + 1))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if head_only:
            return
        with open(f, "rb") as fh:
            fh.seek(start)
            left = end - start + 1
            while left > 0:
                buf = fh.read(min(65536, left))
                if not buf:
                    break
                try:
                    self.wfile.write(buf)
                except (BrokenPipeError, ConnectionResetError):
                    return
                left -= len(buf)

    def _serve(self, head_only):
        f = self.resolve()
        if f is None:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_file(f, head_only=head_only)

    def do_GET(self):
        self._serve(head_only=False)

    def do_HEAD(self):
        self._serve(head_only=True)

    def log_message(self, fmt, *args):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8341)
    ap.add_argument("--host", default="127.0.0.1")
    args = ap.parse_args()
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"brunell lab at http://{args.host}:{args.port}/  (mock: ?mock=1)", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()

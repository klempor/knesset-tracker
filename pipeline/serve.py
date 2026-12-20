"""Serve the site locally, the way it should be served while working on it: the browser is told
to check every file for a newer version (Cache-Control: no-cache), so a change on disk always
shows on the next load. Python's plain http.server says nothing about caching, and browsers then
keep using old copies of the page, the script and the stylesheet.

Run:  python pipeline/serve.py [port]     (default 8000), then open http://localhost:8000
"""
import functools
import http.server
import os
import sys

SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site")


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Handler, directory=SITE))
    print(f"serving {os.path.abspath(SITE)} at http://localhost:{port} (no-cache)")
    server.serve_forever()

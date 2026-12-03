#!/usr/bin/env python3
"""Serve the film locally with caching disabled (edits show up on reload).

    python3 tools/serve.py            # http://127.0.0.1:8766/player/
    python3 tools/serve.py 9000       # another port
"""
import functools
import http.server
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8767


class NoCache(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".mjs": "text/javascript", ".woff2": "font/woff2"}

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


class Server(http.server.ThreadingHTTPServer):
    request_queue_size = 128  # the film loads ~30 modules and fonts at once
    daemon_threads = True


handler = functools.partial(NoCache, directory=str(ROOT))
with Server(("127.0.0.1", PORT), handler) as httpd:
    print(f"放映地址 http://127.0.0.1:{PORT}/player/   （Ctrl+C 停止）", flush=True)
    httpd.serve_forever()

"""Local web server behind the desktop window. It only listens on this computer."""
from __future__ import annotations

import json
import mimetypes
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import fetch
from .core import games, review
from .engine import Cancelled, EngineError, EnginePool, search_limit

WEB = Path(__file__).resolve().parent.parent / "web"
PORT = 51973  # kept stable so the window remembers the username between runs
DEPTHS = range(8, 27)
TYPES = {".webmanifest": "application/manifest+json", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".woff2": "font/woff2",
         ".html": "text/html; charset=utf-8", ".webp": "image/webp"}


class App(ThreadingHTTPServer):
    daemon_threads = True
    # Outside Windows this only skips the wait after the app was closed. On Windows it would let two copies share a port.
    allow_reuse_address = os.name != "nt"

    def __init__(self, port: int = PORT, pool: EnginePool | None = None):
        self._pool = pool
        self._pool_lock = threading.Lock()
        try:
            super().__init__(("127.0.0.1", port), Handler)
        except OSError:  # another copy is already open
            super().__init__(("127.0.0.1", 0), Handler)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}"

    @property
    def pool(self) -> EnginePool:
        with self._pool_lock:
            if self._pool is None:
                self._pool = EnginePool()
            return self._pool

    def server_close(self) -> None:
        super().server_close()
        if self._pool:
            self._pool.close()


class Handler(BaseHTTPRequestHandler):
    server: App

    def log_message(self, *_args) -> None:
        pass

    def _local(self) -> bool:
        """Only this app's own page may talk to the server, not other sites open in a browser."""
        host = f"127.0.0.1:{self.server.server_address[1]}"
        return self.headers.get("Host") == host and self.headers.get("Origin") in (None, f"http://{host}")

    def _reply(self, status: int, body: bytes, kind: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, value, status: int = 200) -> None:
        self._reply(status, json.dumps(value).encode())

    def do_GET(self) -> None:
        if not self._local():
            return self._reply(403, b"")
        path = self.path.split("?")[0].lstrip("/") or "index.html"
        if path == "js/runtime.js":
            return self._reply(200, b'window.WHITE_KNIGHT = "desktop";\n', "text/javascript")
        target = (WEB / path).resolve()
        if not target.is_relative_to(WEB) or not target.is_file():
            return self._reply(404, b"Not found", "text/plain")
        kind = TYPES.get(target.suffix) or mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        self._reply(200, target.read_bytes(), kind)

    def do_POST(self) -> None:
        if not self._local() or self.headers.get("Content-Type") != "application/json":
            return self._reply(403, b"")
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        try:
            if self.path.startswith("/api/core/"):
                name = self.path.removeprefix("/api/core/")
                if name not in review.FUNCTIONS:
                    return self._json({"error": "Unknown request."}, 404)
                return self._reply(200, review.call(name, body).encode())
            data = json.loads(body)
            if self.path == "/api/games":
                entries = fetch.latest(data["source"], data["username"], data.get("speed", "all"))
                return self._json({"ok": games.parse(data["source"], data["username"], entries)})
            if self.path == "/api/analyse":
                return self._analyse(data)
            self._json({"error": "Unknown request."}, 404)
        except (fetch.FetchError, EngineError) as error:
            self._json({"error": str(error)})
        except ConnectionError:
            pass

    def _analyse(self, data: dict) -> None:
        """Stream one JSON line per finished position, so the page can show progress."""
        depth = int(data["depth"])
        if depth not in DEPTHS:
            return self._json({"error": "Unsupported depth."}, 400)
        jobs = [(str(fen), 2 if int(lines) == 2 else 1) for fen, lines in data["jobs"]]
        pool = self.server.pool  # fails here, before the stream starts, when Stockfish is missing
        gone = threading.Event()
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

        def write(value: dict) -> None:
            try:
                self.wfile.write(json.dumps(value).encode() + b"\n")
                self.wfile.flush()
            except OSError:
                gone.set()

        try:
            pool.analyse_many(jobs, search_limit(depth), on_done=lambda i, e: write({"index": i, "eval": e}),
                              cancelled=gone.is_set)
        except Cancelled:
            pass
        except EngineError as error:
            write({"error": str(error)})

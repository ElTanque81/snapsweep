"""Local web app: python -m snapsweep ui   ->  http://127.0.0.1:8765

Binds to 127.0.0.1 only, rejects foreign Host headers (DNS rebinding) and only
touches files that it listed or received itself.
"""
from __future__ import annotations

import json
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from .backends import Backend
from .report import page, thumb
from .scanner import IMAGE_EXT, iter_images, quarantine, redacted_copy, scan_image

HOME = Path.home() / ".snapsweep"


def _tilde(p: Path) -> str:
    """Show paths under the home folder as ~/... in the UI."""
    try:
        return "~/" + str(Path(p).resolve().relative_to(Path.home().resolve()))
    except ValueError:
        return str(p)


class App:
    def __init__(self, backend: Backend, default_path: str):
        self.backend = backend
        self.default_path = default_path
        self.allowed: set[str] = set()
        self.results: dict[str, object] = {}
        # llama-server queues parallel requests itself; transformers models are not thread-safe.
        self.lock = threading.Lock() if backend.name != "llamacpp" else None
        from .cache import ResultCache
        self.cache = ResultCache(HOME / "cache.sqlite", f"{backend.name}:{backend.model_version}")


def make_handler(app: App, port: int):
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # keep the terminal quiet
            pass

        def _send(self, code: int, body: bytes, ctype: str):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code=200):
            self._send(code, json.dumps(obj).encode(), "application/json")

        def _guard(self) -> bool:
            if self.headers.get("Host") not in hosts:
                self._send(403, b"forbidden", "text/plain")
                return False
            return True

        def do_GET(self):
            if not self._guard():
                return
            if self.path in ("/", "/index.html"):
                cfg = {"mode": "live", "model": f"{app.backend.name} · {app.backend.model_version}",
                       "defaultPath": app.default_path, "vlm": app.backend.is_vlm}
                self._send(200, page(cfg).encode(), "text/html; charset=utf-8")
            else:
                self._send(404, b"not found", "text/plain")

        def do_POST(self):
            if not self._guard():
                return
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(n) if n else b""
            try:
                if self.path == "/api/upload":
                    return self._json(self.upload(raw))
                body = json.loads(raw or b"{}")
                route = {"/api/list": self.list, "/api/scan": self.scan, "/api/thumb": self.thumb,
                         "/api/quarantine": self.quarantine, "/api/redact": self.redact}.get(self.path)
                if not route:
                    return self._json({"error": "not found"}, 404)
                self._json(route(body))
            except Exception as e:  # noqa: BLE001
                self._json({"error": str(e)}, 500)

        # ----- routes -------------------------------------------------------
        def list(self, body):
            p = Path(os.path.expanduser(body.get("path") or app.default_path)).resolve()
            if not p.exists():
                return {"error": f"not found: {p}"}
            files = [str(f.resolve()) for f in iter_images(p)]
            app.allowed.update(files)
            return {"files": files}

        def _file(self, body) -> str:
            f = str(Path(body["file"]).resolve())
            if f not in app.allowed:
                raise PermissionError("file was not listed by this app")
            return f

        def scan(self, body):
            f = self._file(body)
            from .cache import file_hash
            from .scanner import _from_cache
            digest = file_hash(f)
            hit = app.cache.get(digest)
            if hit:
                r = _from_cache(f, hit)
            else:
                if app.lock:
                    with app.lock:
                        r = scan_image(Path(f), app.backend)
                else:
                    r = scan_image(Path(f), app.backend)
                app.cache.put(digest, r.to_dict())
            app.results[f] = r
            d = r.to_dict()
            d["cached"] = bool(hit)
            d["thumb"] = thumb(f, blur=r.verdict != "CLEAN")
            return d

        def thumb(self, body):
            return {"thumb": thumb(self._file(body), blur=not body.get("clear"))}

        def quarantine(self, body):
            f = self._file(body)
            dst = quarantine(app.results[f], HOME / "quarantine")
            app.allowed.discard(f)
            return {"path": _tilde(dst)}

        def redact(self, body):
            f = self._file(body)
            return {"path": _tilde(redacted_copy(app.results[f], HOME / "redacted"))}

        def upload(self, raw: bytes):
            name = Path(unquote(self.headers.get("X-Filename", "upload.png"))).name
            name = re.sub(r"[^\w.\- ]", "_", name)
            if Path(name).suffix.lower() not in IMAGE_EXT:
                return {"error": "not an image"}
            inbox = HOME / "inbox"
            inbox.mkdir(parents=True, exist_ok=True)
            dst = inbox / name
            dst.write_bytes(raw)
            app.allowed.add(str(dst.resolve()))
            return {"file": str(dst.resolve())}

    return H


def serve(backend: Backend, port: int = 8765, default_path: str = "~/Pictures"):
    app = App(backend, default_path)
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app, port))
    print(f"SnapSweep is running on http://127.0.0.1:{port}  (backend: {backend.name} · {backend.model_version})")
    print("Press Ctrl+C to stop.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass

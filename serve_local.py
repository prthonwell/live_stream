#!/usr/bin/env python3
"""Local static + /api reverse proxy for the deploy package."""
from __future__ import annotations

import http.client
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent / "frontend" / "dist"
API_HOST = "127.0.0.1"
API_PORT = 8000
HLS_HOST = "127.0.0.1"
HLS_PORT = 8888
LISTEN = ("127.0.0.1", 8080)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        print(f"[proxy] {self.address_string()} - {fmt % args}")

    def do_GET(self) -> None:
        self._dispatch()

    def do_POST(self) -> None:
        self._dispatch()

    def do_PUT(self) -> None:
        self._dispatch()

    def do_DELETE(self) -> None:
        self._dispatch()

    def do_OPTIONS(self) -> None:
        self._dispatch()

    def do_PATCH(self) -> None:
        self._dispatch()

    def _dispatch(self) -> None:
        path = urlsplit(self.path).path
        if path.startswith("/api"):
            self._proxy(API_HOST, API_PORT)
            return
        if path.startswith("/live"):
            self._proxy(HLS_HOST, HLS_PORT)
            return
        self._serve_static(path)

    def _proxy(self, host: str, port: int) -> None:
        length = int(self.headers.get("Content-Length", "0") or "0")
        body = self.rfile.read(length) if length else None
        conn = http.client.HTTPConnection(host, port, timeout=30)
        headers = {
            k: v
            for k, v in self.headers.items()
            if k.lower() not in {"host", "content-length", "connection", "transfer-encoding"}
        }
        try:
            conn.request(self.command, self.path, body=body, headers=headers)
            resp = conn.getresponse()
            data = resp.read()
            self.send_response(resp.status)
            for k, v in resp.getheaders():
                if k.lower() in {"transfer-encoding", "connection", "content-length"}:
                    continue
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)
        except Exception as exc:  # noqa: BLE001
            msg = f"upstream error: {exc}".encode()
            self.send_response(502)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(msg)))
            self.end_headers()
            self.wfile.write(msg)
        finally:
            conn.close()

    def _serve_static(self, path: str) -> None:
        if path in ("", "/"):
            path = "/index.html"
        candidate = (ROOT / path.lstrip("/")).resolve()
        if not str(candidate).startswith(str(ROOT.resolve())) or not candidate.is_file():
            # SPA fallback
            candidate = ROOT / "index.html"
        data = candidate.read_bytes()
        ctype, _ = mimetypes.guess_type(str(candidate))
        self.send_response(200)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    if not ROOT.is_dir():
        raise SystemExit(f"missing frontend dist: {ROOT}")
    httpd = ThreadingHTTPServer(LISTEN, Handler)
    print(f"serving {ROOT} at http://{LISTEN[0]}:{LISTEN[1]} (api -> {API_HOST}:{API_PORT})")
    httpd.serve_forever()

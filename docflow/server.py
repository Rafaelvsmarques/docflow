"""Local JSON API + web interface with a deliberately small attack surface."""
from __future__ import annotations

import argparse
import base64
import binascii
import csv
import io
import json
import re
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from .extract import FIELDS, MAX_BYTES, ProcessingError
from .store import Store, Conflict, NotFound

MAX_REQUEST = MAX_BYTES * 4 // 3 + 2048
PUBLIC_DIR = Path(__file__).with_name("web")

def escape_csv(value):
    """Prevent a spreadsheet application from interpreting data as formulae."""
    text = str(value)
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\r", "\n")) else text

def export_csv(store):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["id", "filename", "sha256", "kind", *FIELDS, "updated_at"])
    for doc in store.approved():
        writer.writerow([escape_csv(value) for value in (
            doc["id"], doc["filename"], doc["sha256"], doc["kind"],
            *(doc["fields"].get(key, "") for key in FIELDS), doc["updated_at"]
        )])
    return output.getvalue().encode("utf-8")

def make_server(store, host="127.0.0.1", port=8765):
    class Handler(BaseHTTPRequestHandler):
        def respond(self, status, data, content_type="application/json; charset=utf-8", extra=None):
            if not isinstance(data, bytes):
                data = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            for name, val in (extra or {}).items():
                self.send_header(name, val)
            self.end_headers()
            self.wfile.write(data)

        def body(self):
            if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
                raise ProcessingError("Content-Type must be application/json.")
            try:
                size = int(self.headers.get("Content-Length", "0"))
            except ValueError as exc:
                raise ProcessingError("Invalid Content-Length.") from exc
            if not 1 <= size <= MAX_REQUEST:
                raise ProcessingError("Request size out of range.")
            try:
                data = json.loads(self.rfile.read(size))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ProcessingError("Invalid JSON.") from exc
            if not isinstance(data, dict):
                raise ProcessingError("JSON object required.")
            return data

        def allowed_host(self):
            # Proteção contra DNS rebinding em uma aplicação exclusivamente local.
            return self.headers.get("Host") in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}")

        def route(self, method):
            if not self.allowed_host():
                self.respond(403, {"error": "Untrusted Host header."})
                return
            if method != "GET":
                origin = self.headers.get("Origin")
                allowed = (f"http://127.0.0.1:{self.server.server_port}", f"http://localhost:{self.server.server_port}")
                if origin is not None and origin not in allowed:
                    self.respond(403, {"error": "Cross-origin request blocked."})
                    return
            try:
                path = self.path
                if method == "GET":
                    asset = {"/": ("index.html", "text/html; charset=utf-8"),
                             "/app.js": ("app.js", "application/javascript; charset=utf-8"),
                             "/style.css": ("style.css", "text/css; charset=utf-8")}.get(path)
                    if asset:
                        return self.respond(200, (PUBLIC_DIR / asset[0]).read_bytes(), asset[1])
                    if path == "/api/documents":
                        return self.respond(200, store.list())
                    if path == "/api/metrics":
                        return self.respond(200, store.metrics())
                    if path == "/api/export.csv":
                        return self.respond(200, export_csv(store), "text/csv; charset=utf-8",
                                            {"Content-Disposition": "attachment; filename=docflow-approved.csv"})
                match = re.fullmatch(r"/api/documents/([1-9][0-9]{0,9})", path)
                if method == "GET" and match:
                    return self.respond(200, store.get(int(match[1])))
                if method == "POST" and path == "/api/documents":
                    data = self.body()
                    if set(data) != {"filename", "content_base64"} or not isinstance(data["content_base64"], str):
                        raise ProcessingError("Expected filename and content_base64.")
                    try:
                        raw = base64.b64decode(data["content_base64"], validate=True)
                    except (binascii.Error, ValueError) as exc:
                        raise ProcessingError("Invalid base64 content.") from exc
                    return self.respond(201, store.ingest(data["filename"], raw))
                if method == "PATCH" and match:
                    data = self.body()
                    if set(data) != {"revision", "kind", "fields", "decision", "note"}:
                        raise ProcessingError("Expected revision, kind, fields, decision and note.")
                    return self.respond(200, store.review(int(match[1]), **data))
                self.respond(404, {"error": "Route not found."})
            except NotFound as exc:
                self.respond(404, {"error": str(exc)})
            except Conflict as exc:
                self.respond(409, {"error": str(exc)})
            except ProcessingError as exc:
                self.respond(422, {"error": str(exc)})
        def do_GET(self):
            self.route("GET")
        def do_POST(self):
            self.route("POST")
        def do_PATCH(self):
            self.route("PATCH")
    return HTTPServer((host, port), Handler)

def main():
    parser = argparse.ArgumentParser(description="DocFlow local document review application.")
    parser.add_argument("--db", default="docflow.sqlite3", help="Local SQLite database path.")
    parser.add_argument("--port", default=8765, type=int)
    parser.add_argument("--container-bind", action="store_true",
                        help="Bind all IPv4 interfaces inside a container; publish only to host loopback.")
    args = parser.parse_args()
    server = make_server(Store(args.db), host="0.0.0.0" if args.container_bind else "127.0.0.1", port=args.port)
    print(f"DocFlow listening on http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

if __name__ == "__main__":
    main()

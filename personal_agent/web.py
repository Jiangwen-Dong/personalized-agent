"""Loopback-only UI and JSON API for one trusted local user."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import threading

from .models import Cancelled, ModelError, reject_number, unique
from .runtime import respond
from .store import Conflict, clean


STATIC = Path(__file__).with_name("static")
ASSETS = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
          "/app.js": ("app.js", "text/javascript"), "/mark.svg": ("mark.svg", "image/svg+xml")}


class Server(ThreadingHTTPServer):
    """Only one generation at a time. Other requests can cancel, edit or read state."""

    def __init__(self, store, model, port=0):
        self.store, self.model = store, model
        self.token = secrets.token_urlsafe(32)
        self.active = {}
        self.guard = threading.Lock()
        super().__init__(("127.0.0.1", port), Handler)

    def api(self, path, data):
        if path == "/api/list":
            return {"chats": self.store.list_chats(), "model": self.model.name,
                    "persistent": self.store.persistent}
        if path == "/api/open":
            return self.store.snapshot(data["id"])
        if path == "/api/source":
            return self.store.inspect(data["id"], data["version"], data["source"])
        if path == "/api/create":
            return {"id": self.store.create(data["project"], data["purpose"], data["memory"])}
        if path == "/api/change":
            self.store.change(data["id"], data["version"], data["action"], data["fields"])
            return {"ok": True}
        if path == "/api/cancel":
            with self.guard:
                stop = self.active.get(data["request"])
                if stop:
                    stop.set()
            return {"cancelled": bool(stop)}
        raise ValueError("Unknown operation.")

    def turn(self, data, send):
        request = clean(data["request"], 64)
        stop = threading.Event()
        with self.guard:
            if self.active:
                raise Conflict("Another turn is running. Try again when it finishes.")
            self.active[request] = stop
        try:
            respond(self.store, self.model, data["id"], data["version"], data["prompt"],
                    emit=send, cancel=stop)
            send({"type": "done"})
        finally:
            with self.guard:
                del self.active[request]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Keep requests, chat IDs and exceptions out of access logs.

    def setup(self):
        super().setup()
        self.connection.settimeout(120)

    def headers_for(self, status, mime):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; "
                         "base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Connection", "close")
        self.end_headers()

    def line(self, item):
        self.wfile.write((json.dumps(item, ensure_ascii=True) + "\n").encode())
        self.wfile.flush()

    def error(self, code, reason):
        self.headers_for(code, "application/json")
        self.line({"error": reason})

    def local(self):
        port = self.server.server_port
        host = self.headers.get("Host")
        return (host in (f"127.0.0.1:{port}", f"localhost:{port}")
                and self.headers.get("Origin") in (None, f"http://{host}"))

    def do_GET(self):
        if not self.local() or self.path not in ASSETS:
            return self.error(404, "Unavailable.")
        filename, mime = ASSETS[self.path]
        self.headers_for(200, mime)
        self.wfile.write((STATIC / filename).read_bytes())

    def do_POST(self):
        auth = self.headers.get("Authorization", "")
        if not (self.local() and secrets.compare_digest(auth.encode(), ("Bearer " + self.server.token).encode())):
            return self.error(403, "Open the current private link printed in your terminal.")
        streaming = False
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if (not 0 < length <= 128_000 or self.headers.get_content_type() != "application/json"
                    or self.headers.get("Transfer-Encoding")):
                return self.error(400, "Send a small JSON object.")
            data = json.loads(self.rfile.read(length), object_pairs_hook=unique, parse_constant=reject_number)
            if not isinstance(data, dict):
                return self.error(400, "Expected a JSON object.")
            if self.path == "/api/turn":
                self.headers_for(200, "application/x-ndjson")
                streaming = True
                self.server.turn(data, self.line)
                return
            result = self.server.api(self.path, data)
            self.headers_for(200, "application/json")
            self.line(result)
            return
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            return
        except Cancelled:
            self.line({"type": "cancelled"})
            return
        except Conflict as exc:
            code, reason = 409, str(exc)
        except (KeyError, TypeError, UnicodeError, RecursionError, json.JSONDecodeError):
            code, reason = 400, "Invalid request."
        except (ModelError, ValueError) as exc:
            code, reason = 400, str(exc)
        except Exception:
            code, reason = 500, "Could not complete the request. Check the model and private storage."
        if streaming:
            self.line({"type": "error", "error": reason})
        else:
            self.error(code, reason)

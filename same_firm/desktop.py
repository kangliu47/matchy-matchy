"""Loopback desktop adapter. Store and catalog remain the application authority."""

import argparse
from dataclasses import asdict
from functools import partial
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit

from same_firm.catalog import ABSTAIN, DECISIONS, PAIRS, TUTORIAL, TUTORIAL_EXPLANATION
from same_firm.store import DEFAULT_DB, Store

ROOT = Path(__file__).resolve().parent.parent
PREVIEW_DB = ROOT / "data" / "desktop-preview.sqlite3"
DIST = ROOT / "desktop" / "dist"


def project_pair(pair):
    """Explicit public projection: no pair identifier or benchmark information."""
    return {"left": asdict(pair.left), "right": asdict(pair.right), "evidence": list(pair.clues)}


def card_token(participant, pair_id):
    # Stable across process restarts, scoped to this local participant. This is
    # an opaque reference, not authentication or protection against source access.
    return hmac.new(participant.encode(), pair_id.encode(), hashlib.sha256).hexdigest()


class DesktopService:
    def __init__(self, store):
        self.store = store

    def participant(self, value):
        if not isinstance(value, str) or len(value) != 24 or not self.store.exists(value):
            raise ValueError("Participant code not found. Check the code and try again.")
        return value

    def state(self, participant):
        current = self.store.current_round(participant)
        rows = [r for r in self.store.assignments(participant) if r["position"] >= current["start_position"]]
        saved = sum(r["decision"] is not None for r in rows)
        result = {"participant": participant, "total": current["card_count"], "submitted": saved}
        if not self.store.tutorial_done(participant):
            return {**result, "stage": "practice", "pair": project_pair(TUTORIAL)}
        active = next((r for r in rows if r["decision"] is None), None)
        if active is None:
            return {**result, "stage": "complete", "uncertain": sum(r["decision"] == ABSTAIN for r in rows)}
        self.store.mark_shown(participant, active["pair_id"])
        return {**result, "stage": "play", "token": card_token(participant, active["pair_id"]),
                "pair": project_pair(PAIRS[active["pair_id"]])}

    def dispatch(self, route, body):
        if route == "/api/start":
            return self.state(self.store.create_participant())
        participant = self.participant(body.get("participant"))
        if route in ("/api/state", "/api/resume"):
            return self.state(participant)
        if route == "/api/practice/explain":
            if body.get("decision") not in DECISIONS:
                raise ValueError("Choose a practice response first.")
            return {"explanation": TUTORIAL_EXPLANATION + " A fund and its manager can share a brand while remaining separate legal entities."}
        if route == "/api/practice/complete":
            self.store.complete_tutorial(participant)
            return self.state(participant)
        if route == "/api/vote":
            token = body.get("token")
            if not isinstance(token, str) or len(token) != 64:
                raise ValueError("Reload saved progress before submitting.")
            pair_id = next((r["pair_id"] for r in self.store.assignments(participant)
                            if hmac.compare_digest(card_token(participant, r["pair_id"]), token)), None)
            if pair_id is None:
                raise ValueError("This card does not belong to the current participant.")
            self.store.submit(participant, pair_id, body.get("decision"))
            return self.state(participant)
        raise ValueError("Unknown action.")


class DesktopHandler(BaseHTTPRequestHandler):
    def __init__(self, *args, service, dist, **kwargs):
        self.service = service
        self.dist = Path(dist).resolve()
        super().__init__(*args, **kwargs)

    def log_message(self, *args):
        # Participant codes and request bodies must not appear in access logs.
        pass

    def respond(self, status, data, content_type="application/json; charset=utf-8"):
        if not isinstance(data, bytes):
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(data)

    def valid_host(self):
        expected = f"127.0.0.1:{self.server.server_port}"
        return self.headers.get("Host") == expected

    def do_GET(self):
        if not self.valid_host():
            return self.respond(403, {"error": "Use the printed loopback URL."})
        path = urlsplit(self.path).path
        if path in ("/", "/index.html"):
            file = self.dist / "index.html"
        elif path.startswith("/assets/"):
            file = (self.dist / path.lstrip("/")).resolve()
            if self.dist / "assets" not in file.parents or file.suffix not in (".js", ".css", ".woff2", ".svg"):
                return self.respond(404, {"error": "Not found."})
        else:
            return self.respond(404, {"error": "Not found."})
        if not file.is_file():
            return self.respond(404, {"error": "Build the desktop app first. See docs/DESKTOP.md."})
        types = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                 ".css": "text/css; charset=utf-8", ".woff2": "font/woff2", ".svg": "image/svg+xml"}
        self.respond(200, file.read_bytes(), types[file.suffix])

    def do_POST(self):
        origin = f"http://127.0.0.1:{self.server.server_port}"
        if (not self.valid_host() or self.headers.get("Origin", origin) != origin
                or self.headers.get("X-Same-Firm") != "desktop"
                or self.headers.get_content_type() != "application/json"):
            return self.respond(403, {"error": "Use this preview's own page to submit."})
        if self.path not in {"/api/start", "/api/resume", "/api/state", "/api/practice/explain", "/api/practice/complete", "/api/vote"}:
            return self.respond(404, {"error": "Not found."})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size < 2 or size > 4096:
                return self.respond(413, {"error": "Invalid request size."})
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict):
                raise ValueError("Expected a JSON object.")
            # Reject structured input before catalog membership tests.
            if any(not isinstance(value, str) for value in body.values()):
                raise ValueError("Expected text fields.")
            result = self.service.dispatch(self.path, body)
        except (ValueError, UnicodeError) as error:
            return self.respond(409, {"error": str(error)})
        except (sqlite3.Error, OSError):
            return self.respond(503, {"error": "Local storage is unavailable. Your saved votes have not been reset. Retry or reload saved progress."})
        self.respond(200, result)


def make_server(store, port=0, dist=DIST):
    return ThreadingHTTPServer(("127.0.0.1", port), partial(DesktopHandler, service=DesktopService(store), dist=dist))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=0, help="Unused loopback port; default chooses one")
    parser.add_argument("--db", type=Path, default=PREVIEW_DB, help="Isolated desktop database")
    arguments = parser.parse_args()
    if arguments.db.resolve() == DEFAULT_DB.resolve():
        parser.error("Use an isolated desktop database, not the Streamlit default.")
    if not (DIST / "index.html").is_file():
        parser.exit(2, "Desktop build missing. Run npm ci and npm run build in desktop/ first.\n")
    try:
        server = make_server(Store(arguments.db), arguments.port)
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.exit(2, f"Cannot start local preview: {error}\nNo existing process was stopped.\n")
    print(f"Same Firm desktop: http://127.0.0.1:{server.server_port}", flush=True)
    print(f"Isolated database: {arguments.db.resolve()}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

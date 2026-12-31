"""Minimal hardened HTTP API for the Docker Compose Zero-Trust lab."""

from __future__ import annotations

import json
import logging
import os
import socket
import sqlite3
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

LOGGER = logging.getLogger("tp-docker-api")


def get_secret_loaded(secret_path: str) -> bool:
    """Return True when the mounted runtime secret file exists and is non-empty."""
    path = Path(secret_path)
    if not path.is_file():
        return False
    return bool(path.read_text(encoding="utf-8").strip())


def check_db_tcp(host: str, port: int) -> bool:
    """Check TCP reachability of the PostgreSQL container on the internal network."""
    try:
        with socket.create_connection((host, port), timeout=1.5):
            return True
    except OSError as exc:
        LOGGER.warning("Database TCP probe failed for %s:%d: %s", host, port, exc)
        return False


def init_store(db_path: str) -> None:
    """Initialize the persistent SQLite item store inside the named volume."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS items (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL)"
        )
        conn.commit()


def list_items(db_path: str) -> list[dict[str, object]]:
    """Return all persisted items ordered by identifier."""
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute("SELECT id, name FROM items ORDER BY id ASC").fetchall()
    return [{"id": int(row[0]), "name": str(row[1])} for row in rows]


def add_item(db_path: str, name: str) -> dict[str, object]:
    """Insert a new item and return the created record."""
    with sqlite3.connect(db_path) as conn:
        cursor = conn.execute("INSERT INTO items (name) VALUES (?)", (name,))
        conn.commit()
        item_id = int(cursor.lastrowid or 0)
    return {"id": item_id, "name": name}


class ApiHandler(BaseHTTPRequestHandler):
    """HTTP handler serving liveness, readiness, diagnostics, and persisted items."""

    db_path: str = os.environ.get("DATA_DB_PATH", "/data/items.db")
    db_host: str = os.environ.get("DB_HOST", "postgres")
    db_port: int = int(os.environ.get("DB_PORT", "5432"))
    secret_path: str = os.environ.get("DB_CRED_FILE", "/run/secrets/db_password")
    app_env: str = os.environ.get("APP_ENV", "production")
    app_version: str = os.environ.get("APP_VERSION", "v1")

    def log_message(self, format: str, *args: object) -> None:
        """Route HTTP access logs through standard structured logging."""
        LOGGER.info("%s - %s", self.address_string(), format % args)

    def _send_json(self, status: HTTPStatus, payload: dict[str, object]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(int(status))
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        """Handle GET probes and read routes."""
        if self.path == "/healthz":
            self._send_json(HTTPStatus.OK, {"status": "alive", "version": self.app_version})
            return

        if self.path == "/readyz":
            db_ok = check_db_tcp(self.db_host, self.db_port)
            secret_ok = get_secret_loaded(self.secret_path)
            status = HTTPStatus.OK if (db_ok and secret_ok) else HTTPStatus.SERVICE_UNAVAILABLE
            self._send_json(
                status,
                {"ready": db_ok and secret_ok, "db_tcp": db_ok, "secret_mounted": secret_ok},
            )
            return

        if self.path in ("/info", "/api/info"):
            self._send_json(
                HTTPStatus.OK,
                {
                    "env": self.app_env,
                    "version": self.app_version,
                    "db_host": self.db_host,
                    "db_reachable": check_db_tcp(self.db_host, self.db_port),
                    "secret_mounted": get_secret_loaded(self.secret_path),
                    "uid": os.getuid(),
                },
            )
            return

        if self.path in ("/items", "/api/items"):
            self._send_json(HTTPStatus.OK, {"items": list_items(self.db_path)})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "route_not_found", "path": self.path})

    def do_POST(self) -> None:
        """Handle POST creation of persisted items."""
        if self.path not in ("/items", "/api/items"):
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "route_not_found"})
            return

        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 4096:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_payload_size"})
            return

        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_json"})
            return

        name = str(data.get("name", "")).strip()
        if not name:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "missing_name"})
            return

        created = add_item(self.db_path, name)
        self._send_json(HTTPStatus.CREATED, created)


def main() -> None:
    """Bootstrap SQLite volume storage and run the threaded HTTP server."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    port = int(os.environ.get("APP_PORT", "8000"))
    init_store(ApiHandler.db_path)
    server = ThreadingHTTPServer(("0.0.0.0", port), ApiHandler)
    LOGGER.info("Listening on port %d (version=%s, uid=%d)", port, ApiHandler.app_version, os.getuid())
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        LOGGER.info("Shutdown requested via SIGINT")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

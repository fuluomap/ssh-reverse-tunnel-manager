from __future__ import annotations

import json
import logging
import re
import sqlite3
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import keyring

from .database import TunnelStore, parse_tunnel
from .manager import KEYRING_SERVICE, TunnelManager

LOGGER = logging.getLogger(__name__)
MAX_BODY_BYTES = 64 * 1024
TUNNEL_ID_PATTERN = re.compile(r"^/api/tunnels/([0-9a-f-]{36})$")


def keyring_store_credentials(tunnel_id: str, credentials: dict[str, str]) -> None:
    if not credentials:
        return
    try:
        keyring.set_password(
            KEYRING_SERVICE, tunnel_id, json.dumps(credentials, ensure_ascii=False)
        )
        stored = keyring.get_password(KEYRING_SERVICE, tunnel_id)
        if stored is None:
            raise RuntimeError("The keyring did not confirm the saved credential.")
    except Exception as error:
        LOGGER.error("Unable to save credentials to the OS keyring (%s).", type(error).__name__)
        raise RuntimeError(
            "Could not save credentials to the OS keyring. Configure a secure "
            "keyring backend and try again."
        ) from error


def keyring_delete_credentials(tunnel_id: str) -> None:
    try:
        keyring.delete_password(KEYRING_SERVICE, tunnel_id)
    except keyring.errors.PasswordDeleteError:
        pass
    except Exception as error:
        LOGGER.error("Unable to remove credentials from the OS keyring (%s).", type(error).__name__)


class DashboardServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def handler_for(store: TunnelStore, manager: TunnelManager, port: int):
    class DashboardHandler(BaseHTTPRequestHandler):
        server_version = "SSHReverseTunnelManager/0.1"
        sys_version = ""

        def do_GET(self) -> None:
            if not self._trusted_request():
                return
            if self.path == "/":
                self._respond_file()
            elif self.path == "/api/tunnels":
                statuses = manager.statuses()
                tunnels = [
                    tunnel.public_dict(statuses.get(tunnel.id))
                    for tunnel in store.list_tunnels()
                ]
                self._respond_json(200, {"tunnels": tunnels})
            else:
                self._respond_json(404, {"error": "Not found."})

        def do_POST(self) -> None:
            if not self._trusted_request():
                return
            if self.path != "/api/tunnels":
                self._respond_json(404, {"error": "Not found."})
                return
            try:
                payload = self._read_json()
                tunnel_id = str(uuid.uuid4())
                tunnel, credentials = parse_tunnel(payload, tunnel_id)
                keyring_store_credentials(tunnel_id, credentials)
                try:
                    store.add_tunnel(tunnel)
                except sqlite3.IntegrityError as error:
                    keyring_delete_credentials(tunnel_id)
                    raise ValueError("A tunnel with this name already exists.") from error
                except Exception:
                    keyring_delete_credentials(tunnel_id)
                    raise
            except ValueError as error:
                self._respond_json(400, {"error": str(error)})
            except Exception:
                LOGGER.exception("Unable to add tunnel.")
                self._respond_json(500, {"error": "Unable to add tunnel."})
            else:
                self._respond_json(201, {"tunnel": tunnel.public_dict()})

        def do_PATCH(self) -> None:
            if not self._trusted_request():
                return
            match = TUNNEL_ID_PATTERN.fullmatch(self.path)
            if not match:
                self._respond_json(404, {"error": "Not found."})
                return
            try:
                payload = self._read_json()
                enabled = payload.get("enabled") if isinstance(payload, dict) else None
                if not isinstance(enabled, bool):
                    raise ValueError("enabled must be true or false.")
                if not store.set_enabled(match.group(1), enabled):
                    self._respond_json(404, {"error": "Tunnel not found."})
                    return
            except ValueError as error:
                self._respond_json(400, {"error": str(error)})
            except Exception:
                LOGGER.exception("Unable to update tunnel.")
                self._respond_json(500, {"error": "Unable to update tunnel."})
            else:
                self._respond_json(200, {"ok": True})

        def do_DELETE(self) -> None:
            if not self._trusted_request():
                return
            match = TUNNEL_ID_PATTERN.fullmatch(self.path)
            if not match:
                self._respond_json(404, {"error": "Not found."})
                return
            tunnel_id = match.group(1)
            if not store.delete_tunnel(tunnel_id):
                self._respond_json(404, {"error": "Tunnel not found."})
                return
            keyring_delete_credentials(tunnel_id)
            self._respond_json(200, {"ok": True})

        def _trusted_request(self) -> bool:
            host = self.headers.get("Host", "").lower()
            allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
            if host not in allowed_hosts:
                self._respond_json(403, {"error": "Requests must use the local dashboard address."})
                return False
            origin = self.headers.get("Origin")
            if origin:
                parsed = urlsplit(origin)
                if parsed.scheme != "http" or parsed.netloc.lower() != host:
                    self._respond_json(403, {"error": "Cross-origin requests are not allowed."})
                    return False
            return True

        def _read_json(self) -> dict:
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError as error:
                raise ValueError("Invalid content length.") from error
            if length < 1 or length > MAX_BODY_BYTES:
                raise ValueError("Request body must be between 1 byte and 64 KiB.")
            try:
                data = json.loads(self.rfile.read(length))
            except (json.JSONDecodeError, UnicodeDecodeError) as error:
                raise ValueError("Request body must contain valid JSON.") from error
            if not isinstance(data, dict):
                raise ValueError("Request body must be a JSON object.")
            return data

        def _respond_file(self) -> None:
            content = (Path(__file__).parent / "static" / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                "script-src 'self' 'unsafe-inline'; frame-ancestors 'none'",
            )
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(content)

        def _respond_json(self, status: int, payload: dict) -> None:
            content = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(content)

        def log_message(self, format: str, *args) -> None:
            LOGGER.info("%s - %s", self.address_string(), format % args)

    return DashboardHandler

from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
from dataclasses import dataclass
from pathlib import Path

import asyncssh
import keyring

from .database import Tunnel, TunnelStore

LOGGER = logging.getLogger(__name__)
KEYRING_SERVICE = "ssh-reverse-tunnel-manager"
POLL_SECONDS = 1.0
INITIAL_RETRY_SECONDS = 1.0
MAX_RETRY_SECONDS = 60.0


@dataclass
class TunnelRuntime:
    tunnel: Tunnel
    task: asyncio.Task
    attempts: int = 0
    state: str = "connecting"
    error: str | None = None

    def public_dict(self) -> dict:
        return {
            "state": self.state,
            "attempts": self.attempts,
            "error": self.error,
        }


class TunnelManager:
    def __init__(self, store: TunnelStore):
        self.store = store
        self._thread: threading.Thread | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._stop_event: asyncio.Event | None = None
        self._ready = threading.Event()
        self._status_lock = threading.Lock()
        self._runtimes: dict[str, TunnelRuntime] = {}
        self._statuses: dict[str, dict] = {}

    def start(self) -> None:
        self._thread = threading.Thread(
            target=self._run_loop, name="tunnel-manager", daemon=True
        )
        self._thread.start()
        if not self._ready.wait(timeout=5):
            raise RuntimeError("Tunnel manager did not start.")

    def _run_loop(self) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self._loop = loop
        self._stop_event = asyncio.Event()
        self._ready.set()
        try:
            loop.run_until_complete(self._manage(self._stop_event))
        finally:
            loop.close()

    def stop(self) -> None:
        if self._loop is None or self._thread is None:
            return
        if self._stop_event is not None:
            self._loop.call_soon_threadsafe(self._stop_event.set)
        self._thread.join(timeout=10)
        if self._thread.is_alive():
            raise RuntimeError("Tunnel manager did not stop cleanly.")

    def statuses(self) -> dict[str, dict]:
        with self._status_lock:
            return {key: value.copy() for key, value in self._statuses.items()}

    async def _manage(self, stop_event: asyncio.Event) -> None:
        try:
            while not stop_event.is_set():
                try:
                    tunnels = await asyncio.to_thread(self.store.list_tunnels)
                    await self._reconcile(tunnels)
                except Exception:
                    LOGGER.exception("Unable to reconcile tunnel list.")
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=POLL_SECONDS)
                except asyncio.TimeoutError:
                    pass
        finally:
            tasks = [runtime.task for runtime in self._runtimes.values()]
            for task in tasks:
                task.cancel()
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)

    async def _reconcile(self, tunnels: list[Tunnel]) -> None:
        wanted = {tunnel.id: tunnel for tunnel in tunnels if tunnel.enabled}
        for tunnel_id, runtime in list(self._runtimes.items()):
            if wanted.get(tunnel_id) != runtime.tunnel:
                runtime.task.cancel()
                await asyncio.gather(runtime.task, return_exceptions=True)
                del self._runtimes[tunnel_id]
                with self._status_lock:
                    self._statuses.pop(tunnel_id, None)
        for tunnel_id, tunnel in wanted.items():
            if tunnel_id not in self._runtimes:
                task = asyncio.create_task(self._run_tunnel(tunnel))
                self._runtimes[tunnel_id] = TunnelRuntime(tunnel, task)

    async def _run_tunnel(self, tunnel: Tunnel) -> None:
        delay = INITIAL_RETRY_SECONDS
        attempts = 0
        while True:
            attempts += 1
            self._set_status(
                tunnel.id, {"state": "connecting", "attempts": attempts, "error": None}
            )
            try:
                options = self._connection_options(tunnel)
                async with asyncssh.connect(**options) as connection:
                    listener = await connection.forward_remote_port(
                        tunnel.remote_host,
                        tunnel.remote_port,
                        tunnel.local_host,
                        tunnel.local_port,
                    )
                    LOGGER.info(
                        "Tunnel %s connected: %s:%s -> %s:%s",
                        tunnel.name,
                        tunnel.remote_host,
                        tunnel.remote_port,
                        tunnel.local_host,
                        tunnel.local_port,
                    )
                    delay = INITIAL_RETRY_SECONDS
                    self._set_status(
                        tunnel.id,
                        {"state": "connected", "attempts": attempts, "error": None},
                    )
                    await listener.wait_closed()
                    raise ConnectionError("SSH reverse forwarding closed.")
            except asyncio.CancelledError:
                raise
            except Exception as error:
                message = f"{type(error).__name__}: {error}"
                LOGGER.warning("Tunnel %s disconnected: %s", tunnel.name, message)
                self._set_status(
                    tunnel.id,
                    {"state": "reconnecting", "attempts": attempts, "error": message},
                )
                await asyncio.sleep(delay)
                delay = min(delay * 2, MAX_RETRY_SECONDS)

    @staticmethod
    def _connection_options(tunnel: Tunnel) -> dict:
        options = {"host": tunnel.ssh_host}
        if tunnel.ssh_port is not None:
            options["port"] = tunnel.ssh_port
        if tunnel.username:
            options["username"] = tunnel.username
        if tunnel.ssh_config_file:
            options["config"] = str(Path(tunnel.ssh_config_file).expanduser())

        if tunnel.auth_method == "agent":
            agent_path = os.environ.get("SSH_AUTH_SOCK")
            if not agent_path:
                raise ValueError("SSH_AUTH_SOCK is not set; no SSH agent is available.")
            options.update(agent_path=agent_path, client_keys=[])
        elif tunnel.auth_method == "key":
            options.update(
                client_keys=[str(Path(tunnel.key_file).expanduser())],
                agent_path=None,
            )
            credentials = TunnelManager._credentials(tunnel.id)
            if credentials.get("passphrase"):
                options["passphrase"] = credentials["passphrase"]
        elif tunnel.auth_method == "password":
            credentials = TunnelManager._credentials(tunnel.id)
            password = credentials.get("password")
            if not password:
                raise ValueError("Password is missing from the OS keyring.")
            options.update(
                password=password,
                preferred_auth=["password"],
                client_keys=[],
                agent_path=None,
            )
        return options

    @staticmethod
    def _credentials(tunnel_id: str) -> dict[str, str]:
        stored = keyring.get_password(KEYRING_SERVICE, tunnel_id)
        if not stored:
            return {}
        value = json.loads(stored)
        if not isinstance(value, dict):
            raise ValueError("Stored credentials have an invalid format.")
        return value

    def _set_status(self, tunnel_id: str, status: dict) -> None:
        with self._status_lock:
            self._statuses[tunnel_id] = status

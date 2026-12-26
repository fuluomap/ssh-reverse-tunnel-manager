from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterator


@dataclass(frozen=True)
class Tunnel:
    id: str
    name: str
    ssh_host: str
    ssh_port: int | None
    username: str | None
    remote_host: str
    remote_port: int
    local_host: str
    local_port: int
    auth_method: str
    key_file: str | None
    ssh_config_file: str | None
    enabled: bool

    def public_dict(self, status: dict | None = None) -> dict:
        result = asdict(self)
        result["enabled"] = self.enabled
        result["status"] = status or {"state": "stopped", "attempts": 0}
        return result


class TunnelStore:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS tunnels (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL UNIQUE,
                    ssh_host TEXT NOT NULL,
                    ssh_port INTEGER,
                    username TEXT,
                    remote_host TEXT NOT NULL,
                    remote_port INTEGER NOT NULL,
                    local_host TEXT NOT NULL,
                    local_port INTEGER NOT NULL,
                    auth_method TEXT NOT NULL,
                    key_file TEXT,
                    ssh_config_file TEXT,
                    enabled INTEGER NOT NULL DEFAULT 1
                )
                """
            )
        if os.name == "posix":
            self.path.chmod(0o600)

    def list_tunnels(self) -> list[Tunnel]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM tunnels ORDER BY name COLLATE NOCASE"
            ).fetchall()
        return [self._from_row(row) for row in rows]

    def get_tunnel(self, tunnel_id: str) -> Tunnel | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM tunnels WHERE id = ?", (tunnel_id,)
            ).fetchone()
        return self._from_row(row) if row else None

    def add_tunnel(self, tunnel: Tunnel) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO tunnels (
                    id, name, ssh_host, ssh_port, username, remote_host,
                    remote_port, local_host, local_port, auth_method, key_file,
                    ssh_config_file, enabled
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tunnel.id,
                    tunnel.name,
                    tunnel.ssh_host,
                    tunnel.ssh_port,
                    tunnel.username,
                    tunnel.remote_host,
                    tunnel.remote_port,
                    tunnel.local_host,
                    tunnel.local_port,
                    tunnel.auth_method,
                    tunnel.key_file,
                    tunnel.ssh_config_file,
                    int(tunnel.enabled),
                ),
            )

    def update_tunnel(self, tunnel: Tunnel) -> bool:
        with self._connection() as connection:
            cursor = connection.execute(
                """
                UPDATE tunnels SET
                    name = ?, ssh_host = ?, ssh_port = ?, username = ?,
                    remote_host = ?, remote_port = ?, local_host = ?,
                    local_port = ?, auth_method = ?, key_file = ?,
                    ssh_config_file = ?, enabled = ?
                WHERE id = ?
                """,
                (
                    tunnel.name,
                    tunnel.ssh_host,
                    tunnel.ssh_port,
                    tunnel.username,
                    tunnel.remote_host,
                    tunnel.remote_port,
                    tunnel.local_host,
                    tunnel.local_port,
                    tunnel.auth_method,
                    tunnel.key_file,
                    tunnel.ssh_config_file,
                    int(tunnel.enabled),
                    tunnel.id,
                ),
            )
        return cursor.rowcount > 0

    def set_enabled(self, tunnel_id: str, enabled: bool) -> bool:
        with self._connection() as connection:
            cursor = connection.execute(
                "UPDATE tunnels SET enabled = ? WHERE id = ?",
                (int(enabled), tunnel_id),
            )
        return cursor.rowcount > 0

    def delete_tunnel(self, tunnel_id: str) -> bool:
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM tunnels WHERE id = ?", (tunnel_id,)
            )
        return cursor.rowcount > 0

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Tunnel:
        return Tunnel(
            id=row["id"],
            name=row["name"],
            ssh_host=row["ssh_host"],
            ssh_port=row["ssh_port"],
            username=row["username"],
            remote_host=row["remote_host"],
            remote_port=row["remote_port"],
            local_host=row["local_host"],
            local_port=row["local_port"],
            auth_method=row["auth_method"],
            key_file=row["key_file"],
            ssh_config_file=row["ssh_config_file"],
            enabled=bool(row["enabled"]),
        )


def parse_tunnel(
    payload: object, tunnel_id: str, *, allow_missing_password: bool = False
) -> tuple[Tunnel, dict[str, str]]:
    if not isinstance(payload, dict):
        raise ValueError("隧道信息格式无效。")

    field_names = {
        "name": "隧道名称",
        "ssh_host": "SSH 主机",
        "ssh_port": "SSH 端口",
        "username": "SSH 用户名",
        "remote_host": "远程监听地址",
        "remote_port": "远程监听端口",
        "local_host": "本地目标地址",
        "local_port": "本地目标端口",
        "auth_method": "认证方式",
        "key_file": "私钥文件",
        "ssh_config_file": "SSH 配置文件",
        "password": "SSH 密码",
        "passphrase": "私钥口令",
    }

    def text(key: str, *, required: bool = False, default: str = "") -> str | None:
        value = payload.get(key, default)
        if value is None and not required:
            return None
        if not isinstance(value, str):
            raise ValueError(f"“{field_names[key]}”必须是文本。")
        value = value.strip()
        if required and not value:
            raise ValueError(f"请填写“{field_names[key]}”。")
        return value or None

    def port(key: str, *, optional: bool = False) -> int | None:
        raw = payload.get(key)
        if optional and (raw is None or raw == ""):
            return None
        if isinstance(raw, bool):
            raise ValueError(f"“{field_names[key]}”必须是 1 到 65535 之间的端口号。")
        try:
            value = int(raw)
        except (TypeError, ValueError) as error:
            raise ValueError(
                f"“{field_names[key]}”必须是 1 到 65535 之间的端口号。"
            ) from error
        if not 1 <= value <= 65535:
            raise ValueError(f"“{field_names[key]}”必须是 1 到 65535 之间的端口号。")
        return value

    name = text("name", required=True)
    ssh_host = text("ssh_host", required=True)
    remote_host = text("remote_host", default="127.0.0.1")
    local_host = text("local_host", default="127.0.0.1")
    auth_method = text("auth_method", default="default")
    key_file = text("key_file")
    ssh_config_file = text("ssh_config_file")
    username = text("username")
    if auth_method not in {"default", "agent", "key", "password"}:
        raise ValueError("请选择默认 SSH、SSH agent、私钥或密码认证方式。")
    if auth_method == "key" and not key_file:
        raise ValueError("使用私钥认证时必须选择私钥文件。")

    credentials = {}
    for key in ("password", "passphrase"):
        value = payload.get(key, "")
        if not isinstance(value, str):
            raise ValueError(f"“{field_names[key]}”必须是文本。")
        if value:
            credentials[key] = value
    if (
        auth_method == "password"
        and "password" not in credentials
        and not allow_missing_password
    ):
        raise ValueError("使用密码认证时必须填写 SSH 密码。")

    return (
        Tunnel(
            id=tunnel_id,
            name=name,
            ssh_host=ssh_host,
            ssh_port=port("ssh_port", optional=True),
            username=username,
            remote_host=remote_host or "127.0.0.1",
            remote_port=port("remote_port"),
            local_host=local_host or "127.0.0.1",
            local_port=port("local_port"),
            auth_method=auth_method,
            key_file=key_file,
            ssh_config_file=ssh_config_file,
            enabled=True,
        ),
        credentials,
    )

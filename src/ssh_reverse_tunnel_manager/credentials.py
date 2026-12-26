from __future__ import annotations

import json
import logging

import keyring

from .manager import KEYRING_SERVICE

LOGGER = logging.getLogger(__name__)


def store_credentials(tunnel_id: str, credentials: dict[str, str]) -> None:
    if not credentials:
        return
    serialized = json.dumps(credentials, ensure_ascii=False)
    try:
        keyring.set_password(KEYRING_SERVICE, tunnel_id, serialized)
        if keyring.get_password(KEYRING_SERVICE, tunnel_id) != serialized:
            raise RuntimeError("系统密钥库未能确认凭据已保存。")
    except Exception as error:
        LOGGER.error("无法将凭据保存到系统密钥库（%s）。", type(error).__name__)
        raise RuntimeError(
            "无法保存凭据。请先配置安全的系统密钥库后重试。"
        ) from error


def get_credentials(tunnel_id: str) -> dict[str, str]:
    stored = keyring.get_password(KEYRING_SERVICE, tunnel_id)
    if not stored:
        return {}
    credentials = json.loads(stored)
    if not isinstance(credentials, dict) or not all(
        isinstance(key, str) and isinstance(value, str)
        for key, value in credentials.items()
    ):
        raise ValueError("系统密钥库中的凭据格式无效。")
    return credentials


def replace_credentials(tunnel_id: str, credentials: dict[str, str]) -> None:
    if credentials:
        store_credentials(tunnel_id, credentials)
    else:
        delete_credentials(tunnel_id)


def delete_credentials(tunnel_id: str) -> None:
    try:
        keyring.delete_password(KEYRING_SERVICE, tunnel_id)
    except keyring.errors.PasswordDeleteError:
        pass
    except Exception as error:
        LOGGER.error(
            "无法从系统密钥库删除凭据（%s）。",
            type(error).__name__,
        )

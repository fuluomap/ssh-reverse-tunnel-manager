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

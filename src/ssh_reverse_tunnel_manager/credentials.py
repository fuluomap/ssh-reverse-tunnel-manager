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
            raise RuntimeError("The keyring did not confirm the saved credential.")
    except Exception as error:
        LOGGER.error("Unable to save credentials to the OS keyring (%s).", type(error).__name__)
        raise RuntimeError(
            "Could not save credentials to the OS keyring. Configure a secure "
            "keyring backend and try again."
        ) from error


def delete_credentials(tunnel_id: str) -> None:
    try:
        keyring.delete_password(KEYRING_SERVICE, tunnel_id)
    except keyring.errors.PasswordDeleteError:
        pass
    except Exception as error:
        LOGGER.error(
            "Unable to remove credentials from the OS keyring (%s).",
            type(error).__name__,
        )

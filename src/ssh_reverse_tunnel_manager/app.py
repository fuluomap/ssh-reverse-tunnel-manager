from __future__ import annotations

import argparse
import logging
import os
from pathlib import Path

from .database import TunnelStore
from .manager import TunnelManager
from .web import DashboardServer, handler_for


def default_data_dir() -> Path:
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / (
            "ssh-reverse-tunnel-manager"
        )
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / (
        "ssh-reverse-tunnel-manager"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage persistent SSH reverse tunnels.")
    parser.add_argument("--host", default="127.0.0.1", help="Dashboard bind address (loopback only).")
    parser.add_argument("--port", type=int, default=8765, help="Dashboard port.")
    parser.add_argument("--data-dir", type=Path, default=default_data_dir())
    args = parser.parse_args()

    if args.host not in {"127.0.0.1", "localhost"}:
        parser.error("The dashboard only supports a loopback bind address.")
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535.")

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    store = TunnelStore(args.data_dir / "tunnels.sqlite3")
    manager = TunnelManager(store)
    server = DashboardServer(
        (args.host, args.port), handler_for(store, manager, args.port)
    )
    try:
        manager.start()
        logging.info("Dashboard listening at http://%s:%s", args.host, args.port)
        server.serve_forever()
    except KeyboardInterrupt:
        logging.info("Shutting down.")
    finally:
        server.server_close()
        manager.stop()


if __name__ == "__main__":
    main()

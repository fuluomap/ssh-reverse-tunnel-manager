from __future__ import annotations

import argparse
import logging
import os
import tkinter as tk
from pathlib import Path

from .database import TunnelStore
from .gui import TunnelManagerApp
from .manager import TunnelManager


def default_data_dir() -> Path:
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / (
            "ssh-reverse-tunnel-manager"
        )
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / (
        "ssh-reverse-tunnel-manager"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="管理持久运行的 SSH 反向隧道。"
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=default_data_dir(),
        help="程序数据目录（默认使用当前用户的数据目录）。",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    store = TunnelStore(args.data_dir / "tunnels.sqlite3")
    manager = TunnelManager(store)
    root = tk.Tk()
    try:
        manager.start()
        TunnelManagerApp(root, store, manager)
        root.mainloop()
    finally:
        manager.stop()


if __name__ == "__main__":
    main()

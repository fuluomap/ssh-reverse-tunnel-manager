# Project guide

## Purpose

This is a Python desktop application for operating persistent SSH reverse
tunnels. The Tkinter/ttk UI is the primary way to add, enable, disable, and
remove tunnels. Avoid making routine tunnel management depend on hand-editing
a configuration file.

## Architecture

- `src/ssh_reverse_tunnel_manager/gui.py` implements the native desktop UI
  using Tkinter/ttk.
- `database.py` persists non-secret tunnel settings in SQLite.
- `manager.py` reconciles the database with live AsyncSSH connections and
  reconnects tunnels after failure.
- Credentials are stored separately using the OS keyring API.

## Development rules

- Keep host-key verification enabled. Never add an insecure bypass.
- Never write passwords or private-key passphrases to SQLite, logs, or
  repository files.
- Validate all user input before saving it; do not rely only on widget limits.
- Add focused tests for behavior changes and run
  `python -m unittest discover -s tests -v`.
- Keep the implementation compatible with Python 3.10+.

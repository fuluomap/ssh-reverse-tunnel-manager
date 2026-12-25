# Project guide

## Purpose

This is a Python local web dashboard for operating persistent SSH reverse
tunnels. The browser UI is the primary way to add, enable, disable, and remove
tunnels. Avoid making routine tunnel management depend on hand-editing a
configuration file.

## Architecture

- `src/ssh_reverse_tunnel_manager/web.py` serves the dashboard and its JSON API
  using the Python standard library.
- `database.py` persists non-secret tunnel settings in SQLite.
- `manager.py` reconciles the database with live AsyncSSH connections and
  reconnects tunnels after failure.
- Credentials are stored separately using the OS keyring API.
- `static/index.html` is the dashboard client.

## Development rules

- Keep the dashboard bound to loopback unless a deliberate, reviewed
  authentication and transport design is added.
- Keep host-key verification enabled. Never add an insecure bypass.
- Never write passwords or private-key passphrases to SQLite, logs, or
  repository files.
- Validate all API input on the server; do not rely on browser form validation.
- Add focused tests for behavior changes and run
  `python -m unittest discover -s tests -v`.
- Keep the implementation compatible with Python 3.10+.

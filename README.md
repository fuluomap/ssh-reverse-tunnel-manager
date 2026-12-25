# SSH Reverse Tunnel Manager

A Python desktop application for keeping one or more SSH reverse tunnels alive.
Manage tunnels in a native Tkinter/ttk window instead of maintaining SSH
command lines or configuration files. The manager reconnects after network
interruptions and applies add, enable, disable, and delete operations while it
is running.

## Features

- Native desktop interface built with Python's standard-library Tkinter/ttk.
- Multi-select tunnel list for batch enable, disable, and delete operations.
- Password, private-key (including encrypted keys), SSH agent, and default
  OpenSSH/AsyncSSH authentication.
- Optional OpenSSH client config for host aliases and connection options.
- Credentials stored in the operating system keyring, not in the tunnel
  database or logs.
- SSH host-key verification remains enabled.
- Automatic reconnect with bounded exponential backoff.

## Install and run

Requires Python 3.10 or newer, Tk support in the Python installation, and an
available secure OS keyring backend for password or key-passphrase
authentication.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install .
python -m ssh_reverse_tunnel_manager
```

The desktop window opens directly. Keep the process running while tunnels are
needed. On Linux distributions where Tk is packaged separately, install the
system Tk package (often named `python3-tk`) before creating the virtual
environment.

On Windows, activate the virtual environment with `.venv\Scripts\activate`;
the same launch command opens the window.

## Add a tunnel

Fill in the form in the application window:

- **SSH host**: server name or an alias from your SSH config.
- **Remote listen address/port**: the address and port opened on the SSH
  server. Use `127.0.0.1` to restrict access to that server; `0.0.0.0` may
  expose the port to other machines and also requires server-side SSH
  configuration to permit it.
- **Local destination address/port**: the service reached from the machine
  running this manager.
- **Authentication**: choose default SSH behavior, an SSH agent, a private
  key, or a password. Passwords and private-key passphrases are saved in the
  OS keyring. Key paths and SSH config paths are saved as ordinary settings.

The SSH server must permit remote TCP forwarding (`AllowTcpForwarding remote`).
The manager does not disable host-key checking; connect to the server once
through a trusted method to establish its host key before relying on it.

## Development

```bash
python -m unittest discover -s tests -v
```

See [AGENTS.md](AGENTS.md) for project conventions and
[docs/SECURITY.md](docs/SECURITY.md) for security notes.

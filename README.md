# SSH Reverse Tunnel Manager

A local web dashboard for keeping one or more SSH reverse tunnels alive. Add
and manage tunnels in the browser instead of maintaining SSH command lines or
configuration files. The manager reconnects after network interruptions and
applies add, enable, disable, and delete operations while it is running.

## Features

- Browser-based tunnel list and add form, served on `127.0.0.1` by default.
- Password, private-key (including encrypted keys), SSH agent, and default
  OpenSSH/AsyncSSH authentication.
- Optional OpenSSH client config for host aliases and connection options.
- Credentials stored in the operating system keyring, not in the tunnel
  database or logs.
- SSH host-key verification remains enabled.
- Automatic reconnect with bounded exponential backoff.

## Install and run

Requires Python 3.10 or newer and an available secure OS keyring backend for
password or key-passphrase authentication.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install .
python -m ssh_reverse_tunnel_manager
```

Open <http://127.0.0.1:8765>. Keep the process running while tunnels are
needed. Change the bind port with `--port`; the dashboard intentionally binds
to loopback only.

On Windows, activate the virtual environment with `.venv\Scripts\activate`.
The same command and dashboard URL work there.

## Add a tunnel

Fill in the dashboard form:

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

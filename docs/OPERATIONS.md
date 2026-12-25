# Operations

Run `python -m ssh_reverse_tunnel_manager` in a persistent user session. The
process hosts the local dashboard and owns all active SSH connections. Closing
the process closes its tunnels; restarting it reloads saved tunnel definitions
from the local SQLite database and reconnects enabled tunnels.

The default data directory is:

- Linux/macOS: `$XDG_DATA_HOME/ssh-reverse-tunnel-manager`, or
  `~/.local/share/ssh-reverse-tunnel-manager`
- Windows: `%LOCALAPPDATA%\ssh-reverse-tunnel-manager`

Override it with `--data-dir`. Use `--port` to change the dashboard port; the
dashboard remains restricted to `127.0.0.1`/`localhost`.

For unattended use, run under the same user account that owns the SSH keys and
keyring. Some desktop keyrings lock when the user session ends; configure an
appropriate secure OS keyring backend before relying on password or encrypted
key authentication in a headless service.

Tunnel changes take effect without restarting the dashboard. Disabling or
deleting a tunnel closes its current SSH forwarding listener. The SSH server
must permit remote forwarding and the chosen remote listen address.

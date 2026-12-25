# Operations

Run `python -m ssh_reverse_tunnel_manager` in a persistent user session. The
desktop application owns all active SSH connections. Closing the window closes
its tunnels; restarting it reloads saved tunnel definitions from the local
SQLite database and reconnects enabled tunnels.

The default data directory is:

- Linux/macOS: `$XDG_DATA_HOME/ssh-reverse-tunnel-manager`, or
  `~/.local/share/ssh-reverse-tunnel-manager`
- Windows: `%LOCALAPPDATA%\ssh-reverse-tunnel-manager`

Override the data directory with `--data-dir`.

The desktop window requires an interactive graphical session. Run it under the
same user account that owns the SSH keys and keyring. Some desktop keyrings lock
when the user session ends; configure an appropriate secure OS keyring backend
before relying on password or encrypted-key authentication.

Tunnel changes take effect without restarting the application. Disabling or
deleting a tunnel closes its current SSH forwarding listener. The SSH server
must permit remote forwarding and the chosen remote listen address.

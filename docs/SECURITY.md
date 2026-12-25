# Security notes

- The dashboard binds only to IPv4 loopback and rejects untrusted `Host` and
  cross-origin requests. Do not expose it through a reverse proxy or bind it to
  a LAN address without first adding authentication and HTTPS.
- Passwords and private-key passphrases are held in the OS keyring. If a secure
  keyring backend is not available, adding a tunnel that requires saved
  credentials fails rather than storing secrets in the database.
- The SQLite database contains connection metadata (including host names,
  user names, and key paths) and is created with owner-only permissions on
  POSIX systems.
- SSH host-key checking is left enabled. Do not disable it to work around
  server setup errors.
- A remote bind address such as `0.0.0.0` can make the forwarded service
  reachable by other hosts, subject to server configuration and firewall
  rules. Prefer `127.0.0.1` unless broader exposure is intentional.
- Treat the manager process and the logged-in OS account as trusted. Any
  process running as that user may be able to access the keyring.

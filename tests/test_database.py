import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from ssh_reverse_tunnel_manager.database import TunnelStore, parse_tunnel


class TunnelDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = TunnelStore(Path(self.temp_dir.name) / "tunnels.sqlite3")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_add_toggle_and_delete_tunnel(self):
        tunnel, _ = parse_tunnel(
            {
                "name": "home",
                "ssh_host": "bastion.example",
                "remote_port": 9000,
                "local_port": 3000,
            },
            "test-id",
        )
        self.store.add_tunnel(tunnel)
        self.assertEqual(self.store.list_tunnels(), [tunnel])
        self.assertTrue(self.store.set_enabled("test-id", False))
        self.assertFalse(self.store.get_tunnel("test-id").enabled)
        self.assertTrue(self.store.delete_tunnel("test-id"))
        self.assertEqual(self.store.list_tunnels(), [])

    def test_password_is_returned_separately_from_tunnel_settings(self):
        tunnel, credentials = parse_tunnel(
            {
                "name": "private",
                "ssh_host": "bastion.example",
                "remote_port": 9000,
                "local_port": 3000,
                "auth_method": "password",
                "password": "not-stored-here",
            },
            "secret-id",
        )
        self.store.add_tunnel(tunnel)
        self.assertEqual(credentials, {"password": "not-stored-here"})
        self.assertNotIn("not-stored-here", repr(self.store.list_tunnels()))

    def test_invalid_port_and_missing_authentication_are_rejected(self):
        base = {
            "name": "home",
            "ssh_host": "bastion.example",
            "remote_port": 9000,
            "local_port": 3000,
        }
        with self.assertRaisesRegex(ValueError, "remote_port"):
            parse_tunnel({**base, "remote_port": 70000}, "id")
        with self.assertRaisesRegex(ValueError, "password is required"):
            parse_tunnel({**base, "auth_method": "password"}, "id")
        with self.assertRaisesRegex(ValueError, "private key file is required"):
            parse_tunnel({**base, "auth_method": "key"}, "id")

    def test_duplicate_names_are_rejected(self):
        tunnel, _ = parse_tunnel(
            {
                "name": "home",
                "ssh_host": "bastion.example",
                "remote_port": 9000,
                "local_port": 3000,
            },
            "first",
        )
        self.store.add_tunnel(tunnel)
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.add_tunnel(replace(tunnel, id="second"))


if __name__ == "__main__":
    unittest.main()

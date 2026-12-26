import runpy
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch


class EntrypointTests(unittest.TestCase):
    def test_main_script_works_without_relative_package_context(self):
        source_root = Path(__file__).parents[1] / "src"
        entrypoint = (
            source_root / "ssh_reverse_tunnel_manager" / "__main__.py"
        )
        app_module = types.ModuleType("ssh_reverse_tunnel_manager.app")
        app_module.main = lambda: None

        with patch.dict(sys.modules, {"ssh_reverse_tunnel_manager.app": app_module}):
            with patch.object(sys, "path", [str(source_root), *sys.path]):
                runpy.run_path(str(entrypoint), run_name="__main__")


if __name__ == "__main__":
    unittest.main()

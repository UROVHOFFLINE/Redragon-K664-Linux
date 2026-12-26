import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from k664 import startup


class LoginTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, XDG_CONFIG_HOME=temp.name)
        env.start()
        self.addCleanup(env.stop)
        self.path = startup.entry_path()

    def test_source_toggle(self):
        self.assertFalse(startup.enabled())
        startup.configure(True)
        self.assertTrue(startup.enabled())
        source = self.path.read_text()
        self.assertIn("Path=" + str(Path.cwd()), source)
        self.assertIn(" -m k664 gui --background", source)
        self.path.write_text(source + "Hidden=true\n")
        self.assertFalse(startup.enabled())
        startup.configure(False)
        self.assertFalse(self.path.exists())

    def test_preserve_foreign_entry_and_symlink(self):
        self.path.parent.mkdir()
        self.path.write_text("foreign")
        for value in (True, False):
            with self.assertRaises(ValueError):
                startup.configure(value)
        target = self.path.rename(self.path.with_suffix(".other"))
        self.path.symlink_to(target)
        with self.assertRaises(ValueError):
            startup.configure(True)
        self.assertEqual(target.read_text(), "foreign")

    def test_archive_path(self):
        with patch.object(startup, "__loader__") as loader:
            loader.archive = "/tmp/100% keyboards/K664.pyz"
            contents = startup.desktop_entry()
            self.assertIn('"/tmp/100%% keyboards/K664.pyz" gui --background', contents)
            self.assertNotIn("Path=", contents)
            loader.archive = "/tmp/test\nExec=other"
            with self.assertRaises(ValueError):
                startup.desktop_entry()

"""Release checks run against a temporary source tree, without GTK or USB."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import build
from k664 import __version__


class PackagingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.source = self.root / "source"
        self.out = self.root / "K664.pyz"
        shutil.copytree(build.ROOT / "k664", self.source / "k664")
        shutil.copyfile(build.ROOT / "LICENSE", self.source / "LICENSE")

    def test_rebuild_inside_source(self):
        output = self.source / "K664.pyz"
        build.build(output, self.source)
        build.build(output, self.source)
        with ZipFile(output) as archive:
            self.assertIn("k664/desktop.py", archive.namelist())
            self.assertNotIn("K664.pyz", archive.namelist())

    def test_reproducible_across_checkouts(self):
        import os
        build.build(self.out, self.source)
        first = self.out.read_bytes()
        second = self.root / "another checkout"
        shutil.copytree(self.source, second)
        for name in build.RUNTIME:
            os.utime(second / name, (1700000000, 1700000000))
            (second / name).chmod(0o644)
        build.build(self.out, second)
        self.assertEqual(self.out.read_bytes(), first)
        self.assertTrue(os.access(self.out, os.X_OK))

    def test_archive_excludes_private_files(self):
        for name in ("before.json", "private.py", "local.bin", "sensitive"):
            (self.source / "k664" / name).write_text("private")
        build.build(self.out, self.source)
        with ZipFile(self.out) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(archive.read("LICENSE"), (build.ROOT / "LICENSE").read_bytes())
            members = {item.filename for item in archive.infolist() if not item.is_dir()}
            self.assertEqual(members, build.RUNTIME | {"__main__.py"})

    def test_standalone_entry_and_resource(self):
        build.build(self.out, self.source)
        version = subprocess.check_output(
            [sys.executable, "-I", self.out, "--version"], cwd=self.root, text=True
        )
        self.assertEqual(version.strip(), __version__)
        check = (
            "import sys; sys.path.insert(0, sys.argv[1]); "
            "from k664.layout import KEYS; assert len(KEYS) == 94"
        )
        subprocess.run([sys.executable, "-I", "-c", check, self.out],
                       cwd=self.root, check=True)

    def test_refuse_symlinked_profile(self):
        profile = self.source / "k664" / "profile.json"
        target = profile.rename(self.root / "private.json")
        profile.symlink_to(target)
        with self.assertRaises(ValueError):
            build.build(self.out, self.source)
        self.assertFalse(self.out.exists())

    def test_reject_source_as_output(self):
        with self.assertRaises(ValueError):
            build.build(self.source / "k664" / "device.py", self.source)

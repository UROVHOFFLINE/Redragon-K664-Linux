"""Bluetooth discovery stays separate from the wired configuration transport."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from k664 import device as d, __main__ as cli


class BluetoothDiscovery(TestCase):
    def test_bus_id_and_descriptor_all_required(self):
        sample = b"synthetic keyboard"
        with TemporaryDirectory() as tmp, patch.object(d, "BT_DESCRIPTOR", sha256(sample).hexdigest()):
            root = Path(tmp)
            for name, data in (
                ("0005:3554:FA07.0001", b"unrelated"),
                ("0005:3554:FA07.0002", None),
                ("0003:3554:FA07.0003", sample),
                ("0005:3554:FA09.0004", sample),
            ):
                node = root / name
                node.mkdir()
                if data is not None:
                    (node / "report_descriptor").write_bytes(data)
            self.assertEqual(d.bluetooth_matches(root), 0)
            for count in (1, 2):
                node = root / f"0005:3554:FA07.00A{count}"
                node.mkdir()
                (node / "report_descriptor").write_bytes(sample)
                self.assertEqual(d.bluetooth_matches(root), count)

    def test_bluetooth_only_scan_is_passive(self):
        with patch.object(cli, "scan", return_value=[]), patch.object(cli, "bluetooth_matches", return_value=1), \
                patch.object(d.os, "open") as opened, patch("sys.argv", ["k664", "scan"]), \
                redirect_stdout(StringIO()) as output:
            self.assertEqual(cli.main(), 0)
            self.assertIn("Bluetooth HID  3554:fa07", output.getvalue())
            self.assertIn("Model unverified", output.getvalue())
            opened.assert_not_called()

    def test_bluetooth_never_used_as_wired_fallback(self):
        with patch.object(d, "scan", return_value=[]), patch.object(d, "bluetooth_matches", return_value=1), \
                patch.object(d.os, "open") as opened, patch.object(d.fcntl, "ioctl") as ioctl:
            for command in (d.read_wired, d.read_fn_slot, d.read_lighting):
                with self.assertRaises(d.DeviceError):
                    command()
            opened.assert_not_called()
            ioctl.assert_not_called()

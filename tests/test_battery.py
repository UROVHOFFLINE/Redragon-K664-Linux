"""Synthetic Bluetooth device records only. No D-Bus, radio or GTK required."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from k664 import __main__ as cli
from k664 import battery as b
from k664.device import DeviceError


ADDRESS = "ab:cd:00:11:22:33"


def records():
    return {
        "/mouse": {
            "org.bluez.Device1": {"Address": "00:00:00:00:00:01", "Connected": True,
                                  "ServicesResolved": True, "Modalias": "usb:v3554pFA07d6701"},
            "org.bluez.Battery1": {"Percentage": 95}},
        "/keyboard": {
            "org.bluez.Device1": {"Address": ADDRESS.upper(), "Connected": True,
                                  "ServicesResolved": True, "Modalias": "usb:v3554pFA07d6701"},
            "org.bluez.Battery1": {"Percentage": 36}},
        "/mouse/s": {"org.bluez.GattService1": {"Device": "/mouse", "UUID": b.SERVICE}},
        "/mouse/s/l": {"org.bluez.GattCharacteristic1": {
            "Service": "/mouse/s", "UUID": b.LEVEL, "Flags": ["read"]}},
        "/keyboard/s": {"org.bluez.GattService1": {"Device": "/keyboard", "UUID": b.SERVICE}},
        "/keyboard/s/l": {"org.bluez.GattCharacteristic1": {
            "Service": "/keyboard/s", "UUID": b.LEVEL, "Flags": ["read", "notify"]}},
    }


class Battery(TestCase):
    def test_identity_from_one_hid_only(self):
        with TemporaryDirectory() as tmp, patch.object(b, "bluetooth_nodes") as nodes:
            hid = Path(tmp)
            for candidates in ([], [hid, hid], [hid]):
                nodes.return_value = candidates
                with self.assertRaises(DeviceError):
                    b._identity()
            (hid / "uevent").write_text("HID_UNIQ=invalid\n")
            with self.assertRaises(DeviceError):
                b._identity()
            (hid / "uevent").write_text(f"HID_UNIQ={ADDRESS.upper()}\n")
            self.assertEqual(b._identity(), ADDRESS)

    def test_report_and_read_path_exclude_other_devices(self):
        objects = records()
        self.assertEqual(b._report(objects, ADDRESS), ("/keyboard", 36))
        self.assertEqual(b._level_path(objects, "/keyboard"), "/keyboard/s/l")
        for percentage in (0, 100):
            objects["/keyboard"]["org.bluez.Battery1"]["Percentage"] = percentage
            self.assertEqual(b._report(objects, ADDRESS)[1], percentage)

    def test_disconnected_unresolved_wrong_id_or_ambiguous(self):
        for key, bad in (("Connected", False), ("ServicesResolved", False),
                         ("Modalias", "usb:v3554pFA09d6701"), ("Address", "")):
            objects = records()
            objects["/keyboard"]["org.bluez.Device1"][key] = bad
            with self.subTest(key=key), self.assertRaises(DeviceError):
                b._report(objects, ADDRESS)
        objects = records()
        objects["/duplicate"] = objects["/keyboard"]
        with self.assertRaises(DeviceError):
            b._report(objects, ADDRESS)

    def test_missing_invalid_and_sentinel_values(self):
        objects = records()
        for bad in (None, -1, True, "45", 101, 255):
            objects["/keyboard"]["org.bluez.Battery1"]["Percentage"] = bad
            with self.subTest(value=bad), self.assertRaises(DeviceError):
                b._report(objects, ADDRESS)
        del objects["/keyboard"]["org.bluez.Battery1"]
        with self.assertRaises(DeviceError):
            b._report(objects, ADDRESS)

    def test_direct_read_requires_one_standard_readable_level(self):
        for key, bad in (("Flags", ["notify"]), ("UUID", "other"), ("Service", "/mouse/s")):
            objects = records()
            objects["/keyboard/s/l"]["org.bluez.GattCharacteristic1"][key] = bad
            with self.subTest(key=key), self.assertRaises(DeviceError):
                b._level_path(objects, "/keyboard")
        objects = records()
        objects["/keyboard/s/l2"] = objects["/keyboard/s/l"]
        with self.assertRaises(DeviceError):
            b._level_path(objects, "/keyboard")

    def test_cli_only_verifies_on_request_and_flags_disagreement(self):
        for direct, status in ((None, 0), (36, 0), (35, 1)):
            argv = ["k664", "battery"] + ([] if direct is None else ["--verify"])
            with patch("sys.argv", argv), redirect_stdout(StringIO()) as out, \
                    patch.object(b, "read_battery", return_value=(36, direct)) as read:
                self.assertEqual(cli.main(), status)
                read.assert_called_once_with(direct is not None)
                self.assertIn("36%", out.getvalue())
                self.assertEqual("GATT" in out.getvalue(), direct is not None)
                self.assertEqual("Readings differ" in out.getvalue(), status == 1)

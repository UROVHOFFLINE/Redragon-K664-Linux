"""Synthetic checks for the opt-in base layer diagnostic."""
from contextlib import nullcontext, redirect_stdout
from io import StringIO
from unittest import TestCase
from unittest.mock import patch, call

from k664 import device as d
from k664.__main__ import main


def response(record=b"\0\x80\0\0"):
    data = bytearray(512)
    for i, hid in [(35, 44), (63, 51), (89, 81)]:
        data[4*i+3] = hid
    data[236:240] = record
    return bytes.fromhex("06 83 00 00 01 00 00 02") + data


class FnChecks(TestCase):
    def capture(self, *frames):
        with patch.object(d, "_wired_interface", return_value=nullcontext(9)), \
                patch.object(d, "_read") as verify, patch.object(d.time, "sleep"), \
                patch.object(d, "_query", side_effect=frames) as query:
            record = d.read_fn_slot()
            verify.assert_called_once_with(9)
            self.assertEqual(query.call_args_list, [call(9, d.BASE_KEYS)] * 2)
            return record

    def test_only_one_slot_returned(self):
        for value in (b"\0\x80\0\0", b"\x0d\0\0\0"):
            self.assertEqual(self.capture(response(value), response(value)), value)

    def test_unstable_or_short(self):
        with self.assertRaises(d.DeviceError):
            self.capture(response(), response(bytes(4)))
        with self.assertRaises(d.DeviceError):
            self.capture(response()[:-1])

    def test_cli_reports_only_known_assignments(self):
        for value, expected in (("00800000", "Right Super"),
                                ("0d000000", "Fn assignment verified"),
                                ("0d010000", "Behavior unknown")):
            record = bytes.fromhex(value)
            with self.subTest(value=value), patch("sys.argv", ["k664", "fn-check"]), \
                    patch.object(d, "read_fn_slot", return_value=record) as read, \
                    redirect_stdout(StringIO()) as output:
                self.assertEqual(main(), 0)
                read.assert_called_once_with()
                self.assertIn(record.hex(" "), output.getvalue())
                self.assertIn(expected, output.getvalue())

    def test_unrecognized_layout(self):
        with self.assertRaises(d.DeviceError):
            self.capture(*[d.BASE_KEYS + bytes(512)] * 2)

    def test_keymap_write_is_rejected(self):
        with patch.object(d.fcntl, "ioctl") as io:
            with self.assertRaises(d.DeviceError):
                d._query(9, bytes.fromhex("06 03 00 00 01 00 00 02"))
            io.assert_not_called()

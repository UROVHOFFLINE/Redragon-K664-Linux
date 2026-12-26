"""Synthetic fixtures for the experimental K664 lighting reads."""
from contextlib import nullcontext
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from k664 import device as d
from k664.snapshot import compare_lighting, load_lighting, save_lighting

SETTINGS = bytes(range(126)) + bytes.fromhex("5a a5")
PALETTE = bytes(483) + d.MODEL_CODE + bytes(23)
CUSTOM = bytes(range(128)) * 3
SAMPLE = {"settings": SETTINGS, "palette": PALETTE, "custom": CUSTOM}


def replies():
    return [d.MODEL + d.MODEL_CODE, d.CONFIG + SETTINGS, d.PALETTE + PALETTE,
            d.CUSTOM + CUSTOM]


class LightingTests(TestCase):
    def capture(self, responses):
        self.headers = []

        def query(fd, header):
            self.headers.append(header)
            return next(responses)

        with patch.object(d, "_wired_interface", return_value=nullcontext(4)), \
                patch.object(d, "_query", side_effect=query), patch.object(d.time, "sleep"):
            return d.read_lighting()

    def test_complete_pair(self):
        self.assertEqual(self.capture(iter(replies()*2)), SAMPLE)
        self.assertEqual(self.headers, [d.MODEL, d.CONFIG, d.PALETTE, d.CUSTOM]*2)

    def test_write_commands_never_reach_transport(self):
        with patch.object(d.fcntl, "ioctl") as io:
            for header in (d.MODEL, d.CONFIG, d.PALETTE, d.CUSTOM):
                with self.assertRaises(d.DeviceError):
                    d._query(4, header[:1] + bytes([header[1] & 0x7f]) + header[2:])
            io.assert_not_called()

    def test_bad_model_stops_queries(self):
        with self.assertRaises(d.DeviceError):
            self.capture(iter([d.MODEL + bytes(6)]))
        self.assertEqual(self.headers, [d.MODEL])

    def test_missing_embedded_model_blocks_custom(self):
        with self.assertRaises(d.DeviceError):
            self.capture(iter(replies()[:2]+[d.PALETTE+bytes(512)]))
        self.assertEqual(self.headers, [d.MODEL, d.CONFIG, d.PALETTE])

    def test_truncated_and_mismatched_frames(self):
        for bad in [replies()[-1][:-1], d.CONFIG + CUSTOM]:
            with self.assertRaises(d.DeviceError):
                self.capture(iter(replies()[:-1]+[bad]))

    def test_change_in_any_block_stops_capture(self):
        for i in (1, 2, 3):
            one = replies()
            altered = bytearray(one[i])
            altered[9] ^= 1
            one[i] = bytes(altered)
            with self.assertRaisesRegex(d.DeviceError, "between readings"):
                self.capture(iter(replies()+one))

    def test_private_export_and_tamper_check(self):
        with TemporaryDirectory() as tmp:
            file = Path(tmp)/"test.json"
            save_lighting(file, SAMPLE)
            self.assertEqual(load_lighting(file), SAMPLE)
            self.assertEqual(file.stat().st_mode & 0o077, 0)
            with self.assertRaises(FileExistsError):
                save_lighting(file, SAMPLE)
            doc = json.loads(file.read_text())
            doc["blocks"]["custom"] = bytes(384).hex()
            file.write_text(json.dumps(doc))
            with self.assertRaises(d.DeviceError):
                load_lighting(file)

    def test_zero_based_block_offsets(self):
        changed = dict(SAMPLE, custom=CUSTOM[:-1]+bytes([253]))
        self.assertEqual(compare_lighting(SAMPLE,changed),
                         {"settings": [], "palette": [], "custom": [(383,127,253)]})

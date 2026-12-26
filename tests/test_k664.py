"""Offline regression tests. No test here should communicate with hardware."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
import stat
import struct

from k664 import device as d
from k664.layout import PROFILE, KEYS, SHORTCUTS
from k664.snapshot import load, save

MODEL_REPLY = bytes.fromhex("06 82 01 00 01 00 06 00 03 00 00 00 00 9c")
SETTINGS = bytes(range(126)) + bytes.fromhex("5a a5")
REPLY = bytes.fromhex("06 84 00 00 01 00 80 00") + SETTINGS


class Discovery(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.dev = self.root / "dev"
        self.dev.mkdir()

    def add(self, port="1-2", mode="wired", number=9):
        usb = self.root / port
        usb.mkdir()
        vid, pid = PROFILE["usb_ids"][mode].split(":")
        for k, v in [("idVendor",vid), ("idProduct",pid),
                     ("bcdDevice",PROFILE["observations"][mode]["bcdDevice"])]:
            (usb/k).write_text(v+"\n")
        for i, entry in enumerate(PROFILE[mode+"_interfaces"]):
            node = f"hidraw{number+i}"
            hid = usb / f"{port}:1.{i}" / "0003:AAAA:BBBB.0004"
            (hid/"hidraw"/node).mkdir(parents=True)
            (self.dev/node).touch()
            (hid/"report_descriptor").write_bytes(bytes.fromhex(entry["descriptor_hex"]))
        return hid

    def test_absent(self):
        self.assertEqual(d.scan(self.root, self.dev), [])
        with self.assertRaises(d.DeviceError):
            d.select([])

    def test_dynamic_node_not_keyboard_interface(self):
        self.add()
        self.add("2-4", "receiver", 14)
        devices = d.scan(self.root, self.dev)
        self.assertEqual(d.select(devices).node, self.dev / "hidraw10")
        self.assertEqual(devices[1].node, self.dev / "hidraw15")

    def test_receiver_only(self):
        self.add(mode="receiver")
        with self.assertRaises(d.DeviceError):
            d.select(d.scan(self.root, self.dev))

    def test_two_boards(self):
        self.add()
        self.add("2-7",number=3)
        with self.assertRaises(d.DeviceError):
            d.select(d.scan(self.root, self.dev))

    def test_untrusted_descriptor(self):
        hid = self.add()
        (hid / "report_descriptor").write_bytes(b"unrecognized")
        with self.assertRaises(d.DeviceError):
            d.select(d.scan(self.root, self.dev))

    def test_access_and_revision(self):
        self.add()
        candidate = d.select(d.scan(self.root, self.dev))
        for invalid in [replace(candidate,access=False), replace(candidate,revision="1007")]:
            with self.assertRaises(d.DeviceError):
                d.select([invalid])

    def test_layout(self):
        self.assertEqual(len(KEYS),94)
        self.assertEqual(len({k["index"] for k in KEYS}),94)
        self.assertEqual(len({k["label"] for k in KEYS}),94)
        self.assertTrue(set(SHORTCUTS).issubset({k["label"] for k in KEYS}))


@patch("k664.device.time.sleep")
class Protocol(TestCase):
    def test_two_queries_and_zero_padding(self, sleep):
        requests = []
        responses = iter([MODEL_REPLY, REPLY])
        def transport(fd, cmd, buf):
            self.assertEqual(len(buf), 520)
            if cmd == 0xC2084806:
                requests.append(bytes(buf))
                return 520
            self.assertEqual(cmd,0xC2084807)
            self.assertEqual(buf[0],6)
            reply = next(responses)
            buf[:len(reply)] = reply
            return len(reply)
        with patch("k664.device.fcntl.ioctl",side_effect=transport):
            self.assertEqual(d._read(7), SETTINGS)
        self.assertEqual(requests, [r[:8] + bytes(512) for r in (MODEL_REPLY,REPLY)])

    def test_wrong_model_stops_before_settings(self, sleep):
        with patch.object(d,"_query",return_value=MODEL_REPLY[:-1]+b"X") as fake:
            with self.assertRaises(d.DeviceError):
                d._read(7)
            fake.assert_called_once_with(7,d.MODEL)

    def test_invalid_reply(self, sleep):
        for invalid in [REPLY[:-1],REPLY[:-1]+b"Z",b"\x06\x04"+REPLY[2:],
                        d.CONFIG+bytes(126)+b"\x5a\xa5",REPLY[:7],REPLY+bytes(1)]:
            with patch.object(d,"_query",side_effect=[MODEL_REPLY,invalid]):
                with self.assertRaises(d.DeviceError):
                    d._read(7)

    def test_write_opcode_blocked(self, sleep):
        with patch("k664.device.fcntl.ioctl") as fake:
            with self.assertRaises(d.DeviceError):
                d._query(7,bytes.fromhex("06 04 00 00 01 00 80 00"))
            fake.assert_not_called()

    def test_short_transmission(self, sleep):
        with patch("k664.device.fcntl.ioctl",return_value=12):
            with self.assertRaises(d.DeviceError):
                d._read(7)

    def test_mismatched_open_handle(self, sleep):
        with patch('k664.device.os.fstat') as s, patch('k664.device.fcntl.ioctl') as io:
            s.return_value.st_mode = stat.S_IFCHR
            with self.assertRaises(d.DeviceError):
                d._check_fd(7)
            self.assertEqual(io.call_count,1)

    def test_input_handle_blocked(self,sleep):
        def ioctl(fd,cmd,buf):
            if cmd == 0x80084803:
                struct.pack_into("=IHH",buf,0,3,0x258a,0x010c)
            elif cmd == 0x90044802:
                desc = bytes.fromhex(PROFILE['wired_interfaces'][0]['descriptor_hex'])
                struct.pack_into('=I',buf,0,len(desc))
                buf[4:4+len(desc)] = desc
            else:
                self.fail("Unexpected device query")
        with patch("k664.device.os.fstat") as s, patch("k664.device.fcntl.ioctl",side_effect=ioctl):
            s.return_value.st_mode = stat.S_IFCHR
            with self.assertRaises(d.DeviceError):
                d._check_fd(7)


class Files(TestCase):
    def test_roundtrip_no_overwrite(self):
        with TemporaryDirectory() as root:
            path = Path(root)/"saved.json"
            save(path,SETTINGS)
            self.assertEqual(load(path),SETTINGS)
            with self.assertRaises(FileExistsError):
                save(path,SETTINGS)
            doc = json.loads(path.read_text())
            doc["settings"] = "ff"+doc["settings"][2:]
            path.write_text(json.dumps(doc))
            with self.assertRaises(d.DeviceError):
                load(path)

    def test_diff(self):
        self.assertEqual(d.changes(SETTINGS,SETTINGS),[])
        self.assertEqual(d.changes(SETTINGS,b"\xff"+SETTINGS[1:]),[(0,0,255)])
        with self.assertRaises(d.DeviceError):
            d.changes(b"",b"")

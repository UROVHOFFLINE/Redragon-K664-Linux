import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from k664 import caps
from k664.device import DeviceError


class CapsTests(unittest.TestCase):
    def test_discovery_requires_descriptor_led_and_slave_node(self):
        with TemporaryDirectory() as directory, patch.dict(
                os.environ, DISPLAY=":77", XDG_SESSION_TYPE="x11"):
            root = Path(directory)
            hid = root / "0003:258A:010C.0012"
            inputs = hid / "input/input7"
            (inputs / "event12").mkdir(parents=True)
            (hid / "report_descriptor").write_bytes(b"test")
            keys = {"0003:258A:010C": ("wired", caps._digest(b"test"))}
            with patch.object(caps, "_run") as run:
                self.assertEqual(caps._targets(root), {})
                with patch.object(caps, "KEYBOARDS", keys):
                    self.assertEqual(caps._targets(root), {})
                    run.assert_not_called()
                    (inputs / "input7::capslock").mkdir()
                    run.side_effect = [
                        b"id=3 [master keyboard (2)]\nid=8 [slave keyboard (3)]\nid=9 [slave keyboard (3)]",
                        b'Device Node (20): "/dev/input/event12"',
                        b'Device Node (20): "/dev/input/event15"']
                    self.assertEqual(caps._targets(root), {"8": ("wired", hid.name)})

    def test_wayland_refused(self):
        with patch.dict(os.environ, XDG_SESSION_TYPE="wayland"):
            with self.assertRaises(DeviceError):
                caps._targets()

    def test_all_transports_independent(self):
        targets = {str(i): (mode, "hid") for i, (mode, _) in enumerate(caps.KEYBOARDS.values())}
        with patch.object(caps, "_targets", return_value=targets), patch.object(
                caps, "change", side_effect=[True, DeviceError("unknown layout"), True]) as change:
            result = caps.reconcile("enable")
            self.assertEqual([call.args[1] for call in change.call_args_list],
                             ["bluetooth", "receiver", "wired"])
            self.assertIn("unknown layout", result)
            self.assertEqual(result.count("correction active"), 2)

    def test_ambiguous_or_unknown_map_no_write(self):
        targets = {"8": ("receiver", "one"), "9": ("receiver", "two")}
        with patch.object(caps, "_targets", return_value=targets), patch.object(
                caps, "_map", return_value=b"custom"), patch.object(caps, "_run") as run:
            with self.assertRaises(DeviceError):
                caps.change("enable", "receiver")
            targets.pop("9")
            with self.assertRaises(DeviceError):
                caps.change("disable", "receiver")
            run.assert_not_called()

    def test_changed_device_and_locked_caps_refused(self):
        with patch.object(caps, "_targets", return_value={"8": ("wired", "new")}), patch.object(
                caps, "_run", return_value=b"Caps Lock: on") as run:
            with self.assertRaises(DeviceError):
                caps._check_target("8", ("wired", "old"))
            run.assert_not_called()
            with self.assertRaises(DeviceError):
                caps._check_target("8", ("wired", "new"))
            run.assert_called_once_with("xset", "q")

    def test_layout_change_before_restore(self):
        with patch.object(caps, "_check_target"), patch.object(caps, "_map", return_value=b"new"), \
                patch.object(caps, "_run") as run:
            with self.assertRaises(DeviceError):
                caps._restore("8", ("wired", "one"))
            run.assert_not_called()

    @patch.dict(os.environ, DISPLAY=":77")
    def test_failed_apply_after_write_rolls_back(self):
        with patch.object(caps, "_targets", return_value={"8": ("wired", "one")}), \
                patch.object(caps, "_check_target"), patch.object(caps, "STOCK", caps._digest(b"s")), \
                patch.object(caps, "TRIAL", caps._digest(b"t")), patch.object(caps, "transform"), \
                patch.object(caps, "_map", side_effect=[b"s", b"s", b"t", b"t", b"s"]), \
                patch.object(caps, "_run", side_effect=[DeviceError("apply failed"), b""]) as run:
            with self.assertRaisesRegex(DeviceError, "apply failed"):
                caps.change("enable", "wired")
            self.assertEqual(run.call_args.args[:3], ("setxkbmap", "-device", "8"))

    def test_secondary_requires_matching_usb_descriptor_and_keys(self):
        with TemporaryDirectory() as directory, patch.object(
                caps, "SECONDARY_DESCRIPTOR", caps._digest(b"secondary")):
            root = Path(directory)
            first = "0003:258A:010C.0001"
            second = "0003:258A:010C.0002"
            (root / "usb/if0" / first).mkdir(parents=True)
            (root / first).symlink_to(root / "usb/if0" / first)
            hid = root / "usb/if1" / second
            (root / second).symlink_to(hid)
            for number, keys in [(1, caps.SECONDARY_KEYS), (2, "0")]:
                node = hid / f"input/input{number}"
                (node / f"event{number}").mkdir(parents=True)
                (node / "capabilities").mkdir()
                (node / "capabilities/key").write_text(keys)
            descriptor = hid / "report_descriptor"
            descriptor.write_bytes(b"unknown")
            nodes = {"event0": ("wired", first)}
            caps._secondary_nodes(root, nodes)
            self.assertEqual(len(nodes), 1)
            descriptor.write_bytes(b"secondary")
            caps._secondary_nodes(root, nodes)
            self.assertEqual(nodes.pop("event1"), ("wired secondary", second))
            self.assertEqual(len(nodes), 1)
            (root / "usb/if1").rename(root / "other")
            (root / second).unlink()
            (root / second).symlink_to(root / "other" / second)
            caps._secondary_nodes(root, nodes)
            self.assertEqual(len(nodes), 1)

    def test_wired_roles_apply_and_restore_independently(self):
        targets = {"8": ("wired", "one"), "9": ("wired secondary", "two")}
        with patch.object(caps, "_targets", return_value=targets), patch.object(
                caps, "change", return_value=True) as change:
            for action in ["enable", "disable"]:
                caps.reconcile(action)
                self.assertEqual([c.args for c in change.call_args_list],
                                 [(action, "wired"), (action, "wired secondary")])
                change.reset_mock()

    def test_login_restore_preserves_termination_option(self):
        with patch.object(caps, "_check_target"), patch.object(caps, "_map"), \
                patch.object(caps, "_digest", side_effect=[caps.LOGIN_TRIAL, caps.LOGIN_STOCK]), \
                patch.object(caps, "_run") as run:
            caps._restore("8", ("wired", "one"), caps.LOGIN_TRIAL)
            self.assertEqual(run.call_args.args[-4:],
                             ("-option", "", "-option", "terminate:ctrl_alt_bksp"))

    def test_cross_profile_change_does_not_restore(self):
        with patch.object(caps, "_check_target"), patch.object(caps, "_map"), \
                patch.object(caps, "_digest", return_value=caps.TRIAL), \
                patch.object(caps, "_run") as run:
            with self.assertRaises(DeviceError):
                caps._restore("8", ("wired", "one"), caps.LOGIN_TRIAL)
            run.assert_not_called()

    @patch.dict(os.environ, DISPLAY=":77")
    def test_login_enable_and_verify(self):
        with patch.object(caps, "_targets", return_value={"8": ("wired", "one")}), \
                patch.object(caps, "_check_target"), patch.object(caps, "_map", return_value=b"x"), \
                patch.object(caps, "_digest", side_effect=[caps.LOGIN_STOCK, caps.LOGIN_STOCK,
                                                          caps.LOGIN_SOURCE, caps.LOGIN_TRIAL]), \
                patch.object(caps, "_run") as run:
            self.assertTrue(caps.change("enable", "wired"))
            self.assertEqual(run.call_args.args[0], "xkbcomp")

"""Passive discovery and restricted HID feature queries for a wired K664.

Never reads input events. No configuration write, macro, or flash commands.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import fcntl
import os
import stat
import struct
import time

# These constants do not depend on the editable layout or any exported state.
WIRED = "258a:010c"
RECEIVER = "3554:fa09"
BLUETOOTH = "3554:fa07"
BT_DESCRIPTOR = "b988557af8618859334898ace5ecf3007fddd9109bada83ce7e067af9b75b47d"
DESCRIPTORS = {
    WIRED: "3244325f728b9a59a78b6aa12eadd4d9069f3e15e7dd817ea2de3a10fb8c6c6f",
    RECEIVER: "e735d480d006c3c73534f2aa0fbf1bfafa687aa763c75beab220411375dba036",
}
MODEL = bytes.fromhex("06 82 01 00 01 00 06 00")
BASE_KEYS = bytes.fromhex("06 83 00 00 01 00 00 02")
CONFIG = bytes.fromhex("06 84 00 00 01 00 80 00")
PALETTE = bytes.fromhex("06 8a 00 00 01 00 00 02")
CUSTOM = bytes.fromhex("06 86 00 00 01 00 80 01")
FRAME = 520

class DeviceError(Exception):
    """Expected discovery or device protocol failure."""

@dataclass(frozen=True)
class Candidate:
    port: str
    usb_id: str
    revision: str
    node: Path | None
    access: bool

    @property
    def mode(self):
        return "Wired USB" if self.usb_id == WIRED else "2.4 GHz receiver"

def scan(root=Path("/sys/bus/usb/devices"), dev=Path("/dev")):
    """Match an exact vendor interface fingerprint, never a fixed hidraw number."""
    result = []
    for usb in sorted(root.glob("*")):
        try:
            ident = ":".join((usb / k).read_text().strip().lower()
                             for k in ("idVendor", "idProduct"))
            if ident not in DESCRIPTORS:
                continue
            rev = (usb / "bcdDevice").read_text().strip()
        except OSError:
            continue
        nodes = []
        for n in usb.glob("*:1.1/0003:*/hidraw/hidraw*"):
            try:
                desc = (n.parent.parent / "report_descriptor").read_bytes()
            except OSError:
                continue
            if sha256(desc).hexdigest() == DESCRIPTORS[ident]:
                nodes.append(dev / n.name)
        node = nodes[0] if len(nodes) == 1 else None
        result.append(Candidate(usb.name, ident, rev, node,
                                bool(node and os.access(node, os.R_OK | os.W_OK))))
    return result

def bluetooth_nodes(root=Path("/sys/bus/hid/devices")):
    """Yield sysfs entries with the tested Bluetooth HID descriptor."""
    for hid in root.glob(f"0005:{BLUETOOTH.upper()}.*"):
        try:
            descriptor = (hid / "report_descriptor").read_bytes()
        except OSError:
            continue
        if sha256(descriptor).hexdigest() == BT_DESCRIPTOR:
            yield hid


def bluetooth_matches(root=Path("/sys/bus/hid/devices")):
    return sum(1 for _ in bluetooth_nodes(root))


def select(devices):
    candidates = [d for d in devices if d.usb_id == WIRED]
    if len(candidates) != 1:
        raise DeviceError("Connect exactly one wired K664 with the mode switch set to OFF.")
    d = candidates[0]
    if d.node is None or d.revision != "1006":
        raise DeviceError("Unrecognized wired revision or HID descriptor. Query blocked.")
    if not d.access:
        raise DeviceError(f"Read/write access unavailable on {d.node}. Check your local desktop session.")
    return d

# Linux asm-generic ioctl encoding (x86/x86-64), <linux/hidraw.h>.
def _check_fd(fd):
    if not stat.S_ISCHR(os.fstat(fd).st_mode):
        raise DeviceError("Expected a HID character device.")
    info = bytearray(8)
    fcntl.ioctl(fd, 0x80084803, info)  # HIDIOCGRAWINFO
    if struct.unpack("=IHH", info) != (3, 0x258a, 0x010c):
        raise DeviceError("Device changed while opening the interface.")
    buf = bytearray(4100)
    struct.pack_into("=I", buf, 0, 227)
    fcntl.ioctl(fd, 0x90044802, buf)  # HIDIOCGRDESC
    size, = struct.unpack_from("=I", buf)
    if size != 227 or sha256(buf[4:4+size]).hexdigest() != DESCRIPTORS[WIRED]:
        raise DeviceError("Wired control descriptor mismatch. Query blocked.")

def _query(fd, header):
    if not isinstance(header, bytes) or header not in (MODEL, CONFIG, PALETTE, CUSTOM, BASE_KEYS):
        raise DeviceError("Unknown query.")
    request = bytearray(header.ljust(FRAME, b"\0"))
    written = fcntl.ioctl(fd, 0xC2084806, request)  # HIDIOCSFEATURE, query only
    if written != FRAME:
        raise DeviceError(f"Incomplete request ({written} bytes).")
    time.sleep(0.030)
    reply = bytearray(FRAME)
    reply[0] = 6
    count = fcntl.ioctl(fd, 0xC2084807, reply)  # HIDIOCGFEATURE
    return bytes(reply[:count])

MODEL_CODE = bytes.fromhex("03 00 00 00 00 9c")  # Psd, Redragon KB.ini

def payload(reply, header):
    length = int.from_bytes(header[6:8], "little")
    if len(reply) not in (8 + length, FRAME) or reply[:8] != header:
        raise DeviceError("Unexpected or incomplete feature response.")
    return reply[8:8+length]

def _read(fd):
    if payload(_query(fd, MODEL), MODEL) != MODEL_CODE:
        raise DeviceError("Model ID differs from the K664 profile. Stopped before config query.")
    time.sleep(0.03)
    data = payload(_query(fd, CONFIG), CONFIG)
    if data[-2:] != b"\x5a\xa5" or not any(data[:-2]):
        raise DeviceError("Missing configuration marker or empty data. Ignoring response.")
    return data

@contextmanager
def _wired_interface():
    device = select(scan())
    fd = os.open(device.node, os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        _check_fd(fd)
        yield fd
    finally:
        os.close(fd)


def read_wired():
    with _wired_interface() as fd:
        return _read(fd)


def read_fn_slot():
    """Read only the base table, twice, and return the four-byte Fn record.

    Only this explicit diagnostic requests the table. Do not log or persist it.
    """
    with _wired_interface() as fd:
        _read(fd)
        time.sleep(0.06)
        first = payload(_query(fd, BASE_KEYS), BASE_KEYS)
        time.sleep(0.06)
        second = payload(_query(fd, BASE_KEYS), BASE_KEYS)
        if first != second:
            raise DeviceError("The two keymap readings disagree.")
        # Validate three nearby HID usage mappings before interpreting slot 59.
        for slot, usage in ((35, 0x2c), (63, 0x33), (89, 0x51)):
            if first[slot * 4:slot * 4 + 4] != bytes((0, 0, 0, usage)):
                raise DeviceError("Base map differs from the tested layout. Fn position unverified.")
        return first[59 * 4:60 * 4]


def _lighting_pass(fd):
    config = _read(fd)
    time.sleep(0.06)
    palette = payload(_query(fd, PALETTE), PALETTE)
    if palette[483:489] != MODEL_CODE:
        raise DeviceError("Lighting table lacks this board's model marker.")
    time.sleep(0.06)
    custom = payload(_query(fd, CUSTOM), CUSTOM)
    return {"settings": config, "palette": palette, "custom": custom}


def read_lighting():
    """Opt-in stable pair of reads. Never interpret an unstable capture."""
    with _wired_interface() as fd:
        first = _lighting_pass(fd)
        time.sleep(0.15)
        second = _lighting_pass(fd)
        if first != second:
            raise DeviceError("Lighting changed between readings. Wait for a stable state.")
        return first


def changes(old, new):
    if len(old) != 128 or len(new) != 128:
        raise DeviceError("Expected two 128-byte settings snapshots.")
    return [(i, a, b) for i, (a, b) in enumerate(zip(old, new)) if a != b]

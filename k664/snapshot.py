"""Local, versioned settings files. No restore or upload path."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from .device import DeviceError, MODEL_CODE, WIRED


def save(path, data):
    doc = {"format": "k664-settings-v1", "utc": datetime.now(timezone.utc).isoformat(),
           "usb_id": WIRED, "model_code": MODEL_CODE.hex(), "revision": "1006",
           "settings": data.hex(), "sha256": sha256(data).hexdigest()}
    with path.open("x", encoding="utf-8") as out:
        json.dump(doc, out, indent=2)
        out.write("\n")


def load(path):
    if path.stat().st_size > 4096:
        raise DeviceError("Snapshot too large.")
    doc = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(doc, dict) or doc.get("format") != "k664-settings-v1"
            or doc.get("usb_id") != WIRED or doc.get("model_code") != MODEL_CODE.hex()
            or doc.get("revision") != "1006" or not isinstance(doc.get("settings"), str)):
        raise DeviceError("Invalid K664 snapshot or wrong model.")
    data = bytes.fromhex(doc["settings"])
    if (len(data) != 128 or data[-2:] != bytes.fromhex("5a a5") or not any(data[:-2])
            or sha256(data).hexdigest() != doc.get("sha256")):
        raise DeviceError("Invalid snapshot data or checksum.")
    return data

# Separate format for the experimental three-block capture. No import to device.
LIGHT_SIZES = {"settings": 128, "palette": 512, "custom": 384}


def _validate_blocks(blocks):
    if set(blocks) != set(LIGHT_SIZES) or any(
        len(blocks[key]) != size for key, size in LIGHT_SIZES.items()
    ):
        raise DeviceError("Incorrect lighting block set or size.")
    data = blocks["settings"]
    if data[-2:] != bytes.fromhex("5a a5") or not any(data[:-2]):
        raise DeviceError("Invalid settings block.")
    if blocks["palette"][483:489] != MODEL_CODE:
        raise DeviceError("Invalid palette marker.")


def save_lighting(path, blocks):
    import os
    _validate_blocks(blocks)
    doc = {"format": "k664-lighting-v1", "utc": datetime.now(timezone.utc).isoformat(),
           "usb_id": WIRED, "model_code": MODEL_CODE.hex(), "revision": "1006",
           "blocks": {key: value.hex() for key, value in blocks.items()},
           "sha256": {key: sha256(value).hexdigest() for key, value in blocks.items()}}
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        json.dump(doc, out, indent=2)
        out.write("\n")


def load_lighting(path):
    with path.open("rb") as stream:
        raw = stream.read(8193)
    if len(raw) > 8192:
        raise DeviceError("Lighting snapshot too large.")
    doc = json.loads(raw)
    if (not isinstance(doc, dict) or doc.get("format") != "k664-lighting-v1"
            or doc.get("usb_id") != WIRED or doc.get("model_code") != MODEL_CODE.hex()
            or doc.get("revision") != "1006" or not isinstance(doc.get("blocks"), dict)
            or not all(isinstance(v, str) for v in doc["blocks"].values())):
        raise DeviceError("Invalid lighting snapshot or wrong model.")
    blocks = {k: bytes.fromhex(v) for k,v in doc["blocks"].items()}
    _validate_blocks(blocks)
    if doc.get("sha256") != {k: sha256(v).hexdigest() for k,v in blocks.items()}:
        raise DeviceError("Lighting snapshot checksum mismatch.")
    return blocks


def compare_lighting(before, after):
    _validate_blocks(before)
    _validate_blocks(after)
    return {
        key: [(i, a, b) for i, (a, b) in enumerate(zip(before[key], after[key])) if a != b]
        for key in LIGHT_SIZES
    }

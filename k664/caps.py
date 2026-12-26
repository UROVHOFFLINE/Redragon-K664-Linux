"""Opt-in X11 Caps Lock overlap workaround for the tested Mint US layout.

Only read device metadata and layout definitions. Never open an event node.
"""
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess

from .device import BT_DESCRIPTOR, DeviceError

# Hash only the known stock and round-tripped maps. Never reset a custom layout.
STOCK = "0e0746bf5f507ac5d73d7614f65d4c1c6bafcebf64edff570957cc2ddc0a75e5"
TRIAL = "b4af801c68f932291ae03043c095b4eed59398537d4bd0b0af62082862fd9cd3"
SOURCE = "d2f822ca2b1e4b27bb66e6b545cfd9a03b2b203c6cc34534439ea0c6f42ae074"
# XFCE may apply the US layout with terminate:ctrl_alt_bksp at login.
LOGIN_STOCK = "e89728a25023d5a1c8a0ff84dd9fc03b98d11633a20e208d96ba1b8a607ea6fc"
LOGIN_SOURCE = "3a7737c5ff853040039eba4d5705e888120f3a349532d77a4077bc97d26572a9"
LOGIN_TRIAL = "e9246f443275666039502cbb27e944a41a7e5be25084dd09c38deb2260a9b8d0"


def _layout(digest):
    if digest in (STOCK, TRIAL):
        return STOCK, SOURCE, TRIAL, ()
    if digest in (LOGIN_STOCK, LOGIN_TRIAL):
        return LOGIN_STOCK, LOGIN_SOURCE, LOGIN_TRIAL, ("-option", "terminate:ctrl_alt_bksp")
    raise DeviceError("Untested X11 layout. Leaving it unchanged.")


# Keyboard input descriptors, distinct from the wired configuration interface.
KEYBOARDS = {
    "0005:3554:FA07": ("bluetooth", BT_DESCRIPTOR),
    "0003:3554:FA09": ("receiver", "cf89ff9426675406e81713358824758754684983211a8d2956047f49f44bf131"),
    "0003:258A:010C": ("wired", "a793c0d945b1047f33e64d404208e5e69fbe5494dc438fc22552d91af3fa396c"),
}


def _digest(data):
    return sha256(data).hexdigest()


def transform(original):
    digest = _digest(original)
    stock, source, _, _ = _layout(digest)
    if digest != stock:
        raise DeviceError("Different XKB layout. Leaving it unchanged.")
    # During unlock, Mod3 distinguishes held Caps from a normal locked state.
    # Do not synthesize Shift, which would also shift digits and punctuation.
    data = original.replace(b'type "ALPHABETIC" {\n        modifiers= Shift+Lock;',
                            b'type "ALPHABETIC" {\n        modifiers= Shift+Lock+Mod3;\n'
                            b'        map[Lock+Mod3]= Level1;\n'
                            b'        map[Shift+Lock+Mod3]= Level2;')
    # This specific map has an unused two-level type. Reuse it to keep the
    # server's existing type count. No Super key refers to this type.
    data = data.replace(b'type "PC_SUPER_LEVEL2" {\n        modifiers= Mod4;\n        map[Mod4]',
                        b'type "PC_SUPER_LEVEL2" {\n        modifiers= Lock;\n        map[Lock]')
    data = re.sub(rb'key <CAPS>\s*\{\s*\[\s*Caps_Lock\s*\]\s*\};', b'''key <CAPS> {
        type= "PC_SUPER_LEVEL2",
        repeat= No,
        symbols[Group1]= [ Caps_Lock, Caps_Lock ],
        actions[Group1]= [ LockMods(modifiers=Lock), LockMods(modifiers=Lock+Mod3,affect=unlock) ]
    };''', data)
    if _digest(data) != source:
        raise DeviceError("Unexpected Caps Lock map. No change applied.")
    return data


def _run(tool, *args, data=None):
    try:
        return subprocess.run(
            ["/usr/bin/" + tool, *args], input=data, capture_output=True,
            env=dict(os.environ, LC_ALL="C"), check=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        raise DeviceError(f"X11 command failed ({tool}).") from exc


# The second wired HID also exposes mouse and consumer controls. Only its
# tested letter-key node lacks a Caps LED and needs the extra mapping.
SECONDARY_DESCRIPTOR = "3244325f728b9a59a78b6aa12eadd4d9069f3e15e7dd817ea2de3a10fb8c6c6f"
SECONDARY_KEYS = "ff80000000000000 80b0ffcd01cfffff febffbffdffffffe"


def _secondary_nodes(root, nodes):
    primary = [name for mode, name in nodes.values() if mode == "wired"]
    if len(primary) != 1:
        return
    try:
        usb = (root / primary[0]).resolve(strict=True).parent.parent
    except OSError:
        return
    for hid in root.glob("0003:258A:010C.*"):
        try:
            if hid.resolve(strict=True).parent.parent != usb:
                continue
            if _digest((hid / "report_descriptor").read_bytes()) != SECONDARY_DESCRIPTOR:
                continue
            for node in hid.glob("input/input*/event*"):
                if (node.parent / "capabilities/key").read_text().strip() == SECONDARY_KEYS:
                    nodes[node.name] = ("wired secondary", hid.name)
        except OSError:
            continue


def _targets(root=Path("/sys/bus/hid/devices")):
    if os.environ.get("XDG_SESSION_TYPE") != "x11" or not os.getenv("DISPLAY"):
        raise DeviceError("This Caps Lock option requires a local X11 session.")
    nodes = {}
    for prefix, (mode, expected) in KEYBOARDS.items():
        for path in root.glob(prefix + ".*"):
            try:
                if _digest((path / "report_descriptor").read_bytes()) != expected:
                    continue
                for node in path.glob("input/input*/event*"):
                    if next(node.parent.glob("input*::capslock"), None):
                        nodes[node.name] = (mode, path.name)
            except OSError:
                continue
    _secondary_nodes(root, nodes)
    if not nodes:
        return {}
    devices = {}
    for line in _run("xinput", "list", "--short").splitlines():
        match = re.search(rb'id=(\d+)\s+\[slave\s+keyboard', line)
        if not match:
            continue
        xid = match[1].decode()
        props = _run("xinput", "list-props", xid)
        node = re.search(rb'Device Node \(\d+\):\s*"/dev/input/(event\d+)"', props)
        if node and node[1].decode() in nodes:
            devices[xid] = nodes[node[1].decode()]
    return devices


def _map(xid):
    return _run("xkbcomp", "-w", "0", "-xkb", "-i", xid, os.environ["DISPLAY"], "-")


def _check_target(xid, identity):
    if _targets().get(xid) != identity:
        raise DeviceError("Keyboard changed during the check. Try again.")
    if not re.search(rb"Caps Lock:\s+off\b", _run("xset", "q")):
        raise DeviceError("Turn Caps Lock off before changing its behavior.")


def _restore(xid, identity, expected=None):
    _check_target(xid, identity)
    current = _digest(_map(xid))
    stock, _, trial, options = _layout(current)
    if current != trial or (expected is not None and current != expected):
        raise DeviceError("Layout changed before restoration. Check the keyboard layout.")
    _run("setxkbmap", "-device", xid, "-rules", "evdev", "-layout", "us",
         "-model", "pc105", "-option", "", *options)
    if _digest(_map(xid)) != stock:
        raise DeviceError("Could not confirm the restored US layout. Reconnect the keyboard.")


def change(action, mode):
    if action not in ("status", "enable", "disable"):
        raise DeviceError("Invalid Caps Lock operation.")
    matches = [(xid, target) for xid, target in _targets().items() if target[0] == mode]
    if len(matches) != 1:
        raise DeviceError(f"Expected one matching {mode} keyboard interface.")
    xid, identity = matches[0]
    original = _map(xid)
    current = _digest(original)
    stock, _, trial, _ = _layout(current)
    if action == "enable" and current == stock:
        patched = transform(original)
        _check_target(xid, identity)
        if _map(xid) != original:
            raise DeviceError("Layout changed. Try again.")
        try:
            _run("xkbcomp", "-w", "0", "-synch", "-i", xid, "-", os.environ["DISPLAY"], data=patched)
            if _digest(_map(xid)) != trial:
                raise DeviceError("X11 did not confirm the Caps Lock mapping.")
        except DeviceError:
            # A failed command may have left the original map intact.
            if _digest(_map(xid)) != stock:
                _restore(xid, identity, trial)
            raise
        current = trial
    elif action == "disable" and current == trial:
        _restore(xid, identity, trial)
        current = stock
    return current == trial


def reconcile(action):
    """Process each connected transport independently, revalidating inside change."""
    modes = sorted({mode for mode, _ in _targets().values()})
    if not modes:
        return "No matching K664 keyboard connected."
    messages = []
    for mode in modes:
        try:
            active = change(action, mode)
            result = "correction active" if active else "original layout"
        except DeviceError as error:
            result = str(error)
        messages.append(f"{mode.capitalize()} — {result}")
    return "  •  ".join(messages)

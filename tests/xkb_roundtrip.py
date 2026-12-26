"""Exercise real XKB tools only on a dedicated disposable Xvfb server."""
import ctypes as ffi
import os
import re
import subprocess
from unittest.mock import patch

from k664 import caps


def overlap(layout):
    """Feed fixed key codes to an offline libxkbcommon state, never to X11."""
    lib = ffi.CDLL("libxkbcommon.so.0")
    ptr, uint = ffi.c_void_p, ffi.c_uint

    def bind(name, result, *args):
        function = getattr(lib, "xkb_" + name)
        function.restype = result
        function.argtypes = args
        return function

    context = bind("context_new", ptr, uint)(0)
    assert context
    keymap = bind("keymap_new_from_string", ptr, ptr, ffi.c_char_p, uint, uint)(
        context, layout, 1, 0)
    assert keymap
    state = bind("state_new", ptr, ptr)(keymap)
    assert state
    update = bind("state_update_key", uint, ptr, uint, uint)
    character = bind("state_key_get_utf32", uint, ptr, uint)
    try:
        # Caps tap, W tap, Caps down, H/1/semicolon before Caps release.
        update(state, 66, 1)
        update(state, 66, 0)
        result = chr(character(state, 25))
        update(state, 25, 1)
        update(state, 25, 0)
        update(state, 66, 1)
        result += "".join(chr(character(state, key)) for key in (43, 10, 47))
        update(state, 66, 0)
        return result + chr(character(state, 43))
    finally:
        bind("state_unref", None, ptr)(state)
        bind("keymap_unref", None, ptr)(keymap)
        bind("context_unref", None, ptr)(context)


def exercise(display):
    env = dict(DISPLAY=display, XDG_SESSION_TYPE="x11", LC_ALL="C")
    with patch.dict(os.environ, env):
        devices = subprocess.check_output(["xinput", "list", "--short"])
        xid = re.search(rb"Xvfb keyboard\s+id=(\d+)", devices)[1].decode()
        other = re.search(rb"XTEST keyboard\s+id=(\d+)", devices)[1].decode()
        master = re.search(rb"Virtual core keyboard\s+id=(\d+)", devices)[1].decode()
        original = caps._map(xid)
        if caps._digest(original) != caps.STOCK:
            raise RuntimeError("This Xvfb version does not match the tested layout")
        assert overlap(original) == "WH1;h"
        untouched = {key: caps._map(key) for key in (other, master)}
        target = {xid: ("wired", "virtual test keyboard")}
        with patch.object(caps, "_targets", return_value=target):
            for action in ("enable", "enable", "disable", "disable"):
                enabled = action == "enable"
                assert caps.change(action, "wired") == enabled
                assert caps.change("status", "wired") == enabled
                assert overlap(caps._map(xid)) == ("Wh1;h" if enabled else "WH1;h")
                assert all(caps._map(key) == value for key, value in untouched.items())
            assert caps._map(xid) == original


if __name__ == "__main__":
    with subprocess.Popen(["Xvfb", "-displayfd", "1", "-noreset", "-nolisten", "tcp"],
                          stdout=subprocess.PIPE) as server:
        try:
            number = int(server.stdout.readline())
            exercise(f":{number}")
        finally:
            server.terminate()
    print("Isolated XKB round trip passed")

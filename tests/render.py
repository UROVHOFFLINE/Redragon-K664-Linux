"""Opt-in GTK smoke test with a mock device in an offscreen window."""
import sys
from unittest.mock import patch
from k664.gui import Dashboard, Gtk, GLib
from k664.device import Candidate, DeviceError, RECEIVER
from k664.layout import KEYS

window = Gtk.OffscreenWindow()
window.set_size_request(900, 675)
data = bytearray(128)
data[10] = 9
data[-2:] = bytes.fromhex("5a a5")

def wait():
    while dash.busy or Gtk.events_pending():
        Gtk.main_iteration_do(True)
    loop = GLib.MainLoop()
    GLib.timeout_add(250, loop.quit)
    loop.run()

with patch("k664.gui.read_wired", return_value=bytes(data)):
    dash = Dashboard(window)
    wait()
    assert "verified" in dash.badge.get_text()
    if len(sys.argv) > 1:
        window.get_pixbuf().savev(sys.argv[1], "png", [], [])
    dash.select.set_active(0)
    assert dash.board.selected == 'Esc'
    dash.select.set_active(93)
    assert dash.board.selected == 'Num0'
    for key, expected in ((";", "Home"), ("Space", "Toggle lighting"),
                          ("Down", "Lower brightness"), ("Up", "Raise brightness")):
        dash.select.set_active(next(i for i, item in enumerate(KEYS) if item["label"] == key))
        assert expected in dash.keyname.get_text()
    dash.refresh.clicked()
    wait()
    assert "Settings bytes unchanged" in dash.delta.get_text()
data[74] = 3
with patch("k664.gui.read_wired",return_value=bytes(data)):
    dash.refresh.clicked()
    wait()
    assert 'Byte 74' in dash.delta.get_text()
with patch("k664.gui.read_wired",side_effect=DeviceError("unplugged")), \
        patch("k664.gui.scan", return_value=[]) as scan, \
        patch("k664.gui.bluetooth_matches", return_value=0) as bluetooth, \
        patch("k664.gui.read_battery", return_value=(36, None)) as battery:
    dash.refresh.clicked()
    wait()
    assert dash.previous is None and not dash.hex.get_text()
    assert dash.badge.get_text() == "Unverified"
    scan.return_value = [Candidate("1-1", RECEIVER, "0102", None, False)]
    dash.refresh.clicked()
    wait()
    assert dash.badge.get_text() == "Receiver only"
    battery.assert_not_called()
    bluetooth.return_value = 1
    dash.refresh.clicked()
    wait()
    assert dash.badge.get_text() == "Bluetooth HID"
    assert "receiver also present" in dash.subtitle.get_text()
    assert "36%" in dash.status.get_text()
    assert not dash.export_btn.get_sensitive()
    battery.side_effect = DeviceError("lost keyboard")
    dash.refresh.clicked()
    wait()
    assert "Battery unavailable" in dash.status.get_text()
    assert "36%" not in dash.status.get_text()
print('GTK smoke test passed')

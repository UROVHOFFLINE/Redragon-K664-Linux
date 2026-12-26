"""Opt-in integration test. Reads actual model + settings, renders only the app."""
import sys
from k664.gui import Dashboard, Gtk, GLib

window = Gtk.OffscreenWindow()
window.set_size_request(900, 675)
dash = Dashboard(window)
while dash.busy:
    Gtk.main_iteration_do(True)
loop = GLib.MainLoop()
GLib.timeout_add(280, loop.quit)
loop.run()
if dash.previous is None:
    raise RuntimeError(dash.subtitle.get_text())
print(dash.status.get_text(),dash.subtitle.get_text())
if len(sys.argv)>1:
    window.get_pixbuf().savev(sys.argv[1], "png", [], [])

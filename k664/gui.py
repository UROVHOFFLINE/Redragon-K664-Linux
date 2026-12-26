"""GTK 3 desktop view. Only explicit reads plus one initial check."""
import math
import threading
from datetime import datetime
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk
from .device import (BLUETOOTH, DeviceError, MODEL_CODE, WIRED, bluetooth_matches,
                     changes, read_wired, scan)
from .layout import KEYS, SHORTCUTS, label
from .battery import read_battery

CSS = b"""
#app { background: #f3f6fb; }
#app label { color: #172439; font-family: 'DejaVu Sans', sans-serif; font-size: 13px; }
#app #title { font-size: 26px; font-weight: bold; letter-spacing: -0.7px; }
#app #eyebrow { color: #315ca8; font-size: 11px; font-weight: bold; letter-spacing: 1.5px; }
#app #small { color: #475c77; font-size: 12px; }
#app #strong { font-size: 14px; font-weight: bold; }
#app #panel { background: #fff; border: 1px solid #dae2ee; border-radius: 14px; padding: 14px 18px; }
#app #ok, #app #wait { border-radius: 16px; padding: 7px 13px; font-size: 12px; font-weight: bold; }
#app #ok { color: #006348; background: #d6f5e8; }
#app #wait { color: #795018; background: #fff0cd; }
#app combobox button, #app combobox cellview, #app combobox arrow { color: #172439; }
#app button { background-image: none; background-color: #fff; border-radius: 8px;
    border: 1px solid #ccd6e5; padding: 7px 13px; box-shadow: none; text-shadow: none; }
#app button:hover { background-color: #e8effb; }
#app button#primary { background-color: #245dcc; border-color: #245dcc; }
#app button#primary:hover { background-color: #204fa8; }
#app button#primary label { color: white; font-weight: bold; }
#app button:disabled { opacity: 0.6; }
#app #hex { font-family: monospace; font-size: 13px; }
"""

def box(vertical=False, spacing=8, name=None):
    obj = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else
                  Gtk.Orientation.HORIZONTAL, spacing=spacing)
    if name:
        obj.set_name(name)
    return obj

def put(parent, widget, expand=False):
    parent.pack_start(widget, expand, True, 0)
    return widget

def text(parent, value="", name="small", expand=False):
    item = Gtk.Label(label=value, xalign=0)
    item.set_name(name)
    item.set_valign(Gtk.Align.CENTER)
    return put(parent, item, expand)

def color(c, value):
    c.set_source_rgb(*(int(value[i:i+2], 16)/255 for i in (0, 2, 4)))

def rect(c, x, y, w, h, r, fill):
    c.new_sub_path()
    for i, (a,b) in enumerate(((x+w-r,y+r), (x+w-r,y+h-r), (x+r,y+h-r), (x+r,y+r))):
        c.arc(a, b, r, (i-1)*math.pi/2, i*math.pi/2)
    c.close_path()
    color(c, fill)
    c.fill()

class Board(Gtk.DrawingArea):
    def __init__(self, on_select):
        super().__init__()
        self.on_select = on_select
        self.selected = 'Down'
        self.set_size_request(685, 238)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("button-press-event", self._click)
        self.connect("draw", self._draw)
        self.get_accessible().set_name("K664 layout. Select a key from the adjacent list for details.")

    def transform(self):
        w, h = self.get_allocated_width(), self.get_allocated_height()
        scale = min(w / 714, h / 261)
        return scale, w/2 - 378*scale, h/2 - 148*scale

    def _click(self, widget, event):
        scale, x, y = self.transform()
        for i, k in enumerate(KEYS):
            l,t,r,b = k["ui_rectangle"]
            if l-2 <= (event.x-x)/scale <= r+2 and t-2 <= (event.y-y)/scale <= b+2:
                self.on_select(i)
                return True
        return False

    def _draw(self, widget, c):
        scale, x, y = self.transform()
        c.translate(x,y)
        c.scale(scale,scale)
        rect(c, 22,18,713,260,15,"bac9df")
        rect(c, 22,18,713,256,15,"dce6f4")
        c.select_font_face("DejaVu Sans", 0, 1)
        for k in KEYS:
            name = k['label']
            l,t,r,b = k["ui_rectangle"]
            selected = (name == self.selected or
                        (name == 'FN' and self.selected in SHORTCUTS))
            dark = name in SHORTCUTS or name == 'FN'
            fill, font, shadow = ("ffffff","223754","a4b6ce")
            if name.startswith('Num') or t == 33 or name in ('Tab','CapsLock','LShift','LCtrl','LWin','LAlt','RAlt','RCtrl','Backspace'):
                fill, shadow = "b7cff1","8ba9d1"
            if dark:
                fill, font, shadow = "304c7c", "ffffff","20385e"
            if selected:
                fill, font, shadow = "245fe3","ffffff","123a9c"
            rect(c,l-2,t,r-l+4,b-t+1,5,shadow)
            rect(c,l-2,t-1,r-l+4,b-t-1,5,fill)
            name = label(name)
            c.set_font_size(13 if len(name)==1 else 10)
            if c.text_extents(name)[2] > r-l-1:
                c.set_font_size(8.5)
            xb,yb,w,h,_,_ = c.text_extents(name)
            c.move_to((l+r-w)/2-xb,(t+b-h)/2-yb-1.5)
            color(c,font)
            c.show_text(name)
        return False

class Dashboard:
    def __init__(self, window):
        self.window, self.previous = window, None
        self.busy = False
        style = Gtk.CssProvider()
        style.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(window.get_screen(), style,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        window.set_title("K664  •  Gloria Pro")
        window.set_default_size(900, 675)
        window.set_name("app")
        window.set_border_width(0)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        window.add(scroll)
        self.body = body = box(True, 14)
        body.set_border_width(22)
        scroll.add(body)
        head = put(body,box())
        names = put(head,box(True,3),True)
        text(names,"REDRAGON   /   K664","eyebrow")
        text(names,"Gloria Pro","title")
        self.badge = text(head,"Checking devices","wait")
        self.refresh = put(head,Gtk.Button(label="Read keyboard"))
        self.refresh.set_name("primary")
        self.refresh.set_valign(Gtk.Align.CENTER)
        self.refresh.connect("clicked",self.read)
        info = put(body,box(True,5,"panel"))
        self.status = text(info,"Looking for the wired K664…","strong")
        self.subtitle = text(info)
        self.subtitle.set_line_wrap(True)
        self.subtitle.set_max_width_chars(90)
        area = put(body,box(True,9,"panel"))
        line = put(area,box())
        text(line,"Key explorer","strong",True)
        text(line,"94 keys   /   Select a key to inspect it")
        self.select = Gtk.ComboBoxText()
        self.select.get_accessible().set_name("Select key")
        for key in KEYS:
            self.select.append_text(key["label"])
        self.board = put(area,Board(self.select.set_active),True)
        keyrow = put(area,box(False,12))
        put(keyrow,self.select)
        self.keyname = text(keyrow,"","strong",True)
        self.index = text(keyrow)
        self.select.connect("changed",self.on_key)
        self.select.set_active(next(i for i,k in enumerate(KEYS) if k["label"]=="RShift"))
        log = put(body,box(True,7,"panel"))
        row = put(log,box())
        text(row,"Settings comparison","strong",True)
        self.stamp = text(row)
        self.export_btn = put(row,Gtk.Button(label="Save snapshot"))
        self.export_btn.connect("clicked",self.export)
        self.export_btn.set_sensitive(False)
        self.delta = text(log,"Waiting for a verified reading…")
        self.delta.set_line_wrap(True)
        self.delta.set_max_width_chars(88)
        self.expander = put(log,Gtk.Expander(label="View settings bytes"))
        self.hex = Gtk.Label(xalign=0)
        self.hex.set_name("hex")
        self.expander.add(self.hex)
        self.hex.set_selectable(True)
        self.expander.set_sensitive(False)
        text(body,"Hardware read-only   •   Shortcut guide only, no live RGB preview   •   No keystrokes recorded")
        window.show_all()
        self.read()

    def export(self, *_):
        from .snapshot import save
        from pathlib import Path
        if self.previous is None:
            return
        dialog = Gtk.FileChooserDialog(title="Save settings snapshot", transient_for=self.window,
                                       action=Gtk.FileChooserAction.SAVE)
        dialog.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Save", Gtk.ResponseType.ACCEPT)
        dialog.set_current_name(datetime.now().strftime("k664-%Y%m%d-%H%M%S.json"))
        try:
            if dialog.run() == Gtk.ResponseType.ACCEPT:
                path = Path(dialog.get_filename())
                save(path, self.previous)
                self.delta.set_text("Saved " + path.name)
        except FileExistsError:
            self.delta.set_text("File exists. Choose another name to keep both snapshots.")
        except OSError as exc:
            self.delta.set_text("Could not save the snapshot. " + str(exc))
        finally:
            dialog.destroy()

    def on_key(self, combo):
        if combo.get_active()<0:
            return
        key = KEYS[combo.get_active()]
        name = self.board.selected = key["label"]
        self.board.queue_draw()
        tip = SHORTCUTS.get(name)
        self.keyname.set_text(f"Fn + {('Right Shift' if name=='RShift' else label(name))}   ·   {tip}" if tip else name)
        self.index.set_text(f"{key['id']}    /    Layout index {key['index']}")

    def read(self, *_):
        if self.busy:
            return
        self.busy = True
        self.refresh.set_sensitive(False)
        self.export_btn.set_sensitive(False)
        self.badge.set_name("wait")
        self.badge.set_text("Checking devices")
        threading.Thread(target=self.worker,daemon=True).start()

    def worker(self):
        try:
            data = read_wired()
            GLib.idle_add(self.update,data,None)
        except (OSError,DeviceError) as error:
            devices = scan()
            wired = any(d.usb_id == WIRED for d in devices)
            if not wired and bluetooth_matches():
                label = "Bluetooth HID"
                message = f"{BLUETOOTH} matches the tested Bluetooth descriptor. Model unverified."
                if devices:
                    message += " USB receiver also present."
                try:
                    percent, _ = read_battery()
                    status = f"Bluetooth keyboard   ·   Battery {percent}%   ·   BlueZ read at {datetime.now():%H:%M:%S}"
                except DeviceError:
                    status = "Bluetooth keyboard   ·   Battery unavailable"
            else:
                label = "Receiver only" if devices and not wired else "Unverified"
                message = str(error)
                status = "Wired verification unavailable"
            GLib.idle_add(self.update,None,(label,message,status))

    def update(self,data,error):
        self.busy = False
        self.refresh.set_sensitive(True)
        if error:
            self.badge.set_text(error[0])
            self.status.set_text(error[2])
            self.subtitle.set_text(error[1])
            self.previous = None
            self.delta.set_text("Connect via USB, then choose Read keyboard. The layout is available offline.")
            self.stamp.set_text("")
            self.hex.set_text("")
            self.expander.set_expanded(False)
            self.expander.set_sensitive(False)
        else:
            self.badge.set_text("✓  Model verified")
            self.badge.set_name("ok")
            self.status.set_text("Wired USB   ·   K664WBP-RGB-PRO")
            self.subtitle.set_text(f"{WIRED}    /    Model {MODEL_CODE.hex(' ')}    /    128 settings bytes    /    Marker 5A A5")
            self.stamp.set_text("Last read  " + datetime.now().strftime("%H:%M:%S"))
            if self.previous is None:
                msg = "Baseline captured. Try one lighting shortcut, then choose Read keyboard to compare."
            else:
                diff = changes(self.previous,data)
                msg = "Settings bytes unchanged. Fn + Space can toggle lighting without changing them." if not diff else "    ·    ".join(
                    f"Byte {i}: {a:02X} → {b:02X}" for i,a,b in diff[:8])
                if len(diff)>8:
                    msg += f"    + {len(diff)-8} more"
            self.delta.set_text(msg)
            self.hex.set_text("\n".join(f"{i:03d}    {data[i:i+16].hex(' ')}" for i in range(0,128,16)))
            self.expander.set_sensitive(True)
            self.previous = data
            self.export_btn.set_sensitive(True)
        return False


def run(background=False):
    if not Gtk.init_check(None)[0]:
        raise DeviceError("No graphical display available. Run check from your desktop terminal.")
    from .desktop import Application
    return Application().run(["k664"] + (["background"] if background else []))

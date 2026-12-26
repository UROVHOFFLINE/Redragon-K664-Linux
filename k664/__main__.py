"""Entry points for the desktop app and Linux diagnostics."""
import argparse
from .snapshot import load, save, save_lighting, load_lighting, compare_lighting
from hashlib import sha256
from pathlib import Path
import sys
from . import __version__
from .device import (BLUETOOTH, DeviceError, MODEL_CODE, WIRED, bluetooth_matches,
                     scan, read_wired, read_lighting, changes)


def main():
    cli = argparse.ArgumentParser(description="K664 Gloria Pro • Linux diagnostics. No settings writes.")
    cli.add_argument("--version", action="version", version=__version__)
    sub = cli.add_subparsers(dest="mode")
    sub.add_parser("scan", help="Check USB and Bluetooth HID devices in sysfs")
    battery = sub.add_parser("battery", help="Show the Bluetooth keyboard battery reported by BlueZ")
    battery.add_argument("--verify", action="store_true",
                         help="Also read the keyboard's Bluetooth Battery Level and compare")
    gui = sub.add_parser("gui", help="Open the GTK dashboard (default)")
    gui.add_argument("--background", action="store_true", help="Start in the system tray")
    sub.add_parser("check", help="Confirm model and validate wired settings")
    sub.add_parser("fn-check", help="Inspect the wired Fn assignment without observing keypresses")
    snap = sub.add_parser("snapshot", help="Save current wired settings to a new file")
    snap.add_argument("file", type=Path)
    diff = sub.add_parser("diff", help="Compare two snapshots offline")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    lighting = sub.add_parser("lighting", help="Read and verify three wired lighting blocks twice")
    lighting.add_argument("file", type=Path)
    compare = sub.add_parser("lighting-diff", help="Compare three-block captures offline")
    compare.add_argument("before", type=Path)
    compare.add_argument("after", type=Path)
    args = cli.parse_args()
    try:
        if args.mode in (None, "gui"):
            try:
                from .gui import run
            except (ImportError, ValueError) as err:
                raise DeviceError("GTK 3 with Python GI/Cairo is required for the desktop app. "
                                  "Use the check command for terminal diagnostics.") from err
            return run(getattr(args, "background", False))
        elif args.mode == "battery":
            from .battery import read_battery
            reported, direct = read_battery(args.verify)
            print(f"K664 Bluetooth battery (BlueZ)  {reported}%")
            if direct is not None:
                print(f"Keyboard Battery Level (GATT)  {direct}%")
                if direct != reported:
                    print("Readings differ. BlueZ may be behind. Check again after the next update.")
                    return 1
                print("Readings match.")
        elif args.mode == "fn-check":
            from .device import read_fn_slot
            record = read_fn_slot()
            print("Fn slot 59:", record.hex(" "))
            if record == bytes.fromhex("00 80 00 00"):
                print("Matches the Right Super assignment observed on the wired test unit.")
            elif record == bytes.fromhex("0d 00 00 00"):
                print("Matches the Fn assignment verified on wired revision 1006.")
                print("To check the key itself, try Fn + semicolon for Home in a text editor.")
            else:
                print("Unrecognized assignment. Behavior unknown.")
        elif args.mode == "lighting":
            blocks = read_lighting()
            save_lighting(args.file, blocks)
            print("Two matching reads saved to", args.file)
            for key, data in blocks.items():
                print(key, len(data), "bytes", sha256(data).hexdigest()[:16])
        elif args.mode == "lighting-diff":
            delta = compare_lighting(load_lighting(args.before), load_lighting(args.after))
            for key, differences in delta.items():
                print(key, len(differences), "changed bytes")
                for i, a, b in differences:
                    print(f"  Offset {i:03d} (0x{i:02x})  {a:02x} → {b:02x}")
        elif args.mode == "diff":
            delta = changes(load(args.before), load(args.after))
            for i, a, b in delta:
                print(f"Offset {i:03d} (0x{i:02x})  {a:02x} → {b:02x}")
            print(f"{len(delta)} changed bytes")
        elif args.mode == "scan":
            devices = scan()
            for d in devices:
                print(f"{d.mode}  {d.usb_id}  rev {d.revision}  {d.node or 'unmatched interface'}"
                      f"  access={'yes' if d.access else 'no'}")
            count = bluetooth_matches()
            if count:
                print(f"Bluetooth HID  {BLUETOOTH}  descriptor matches={count}  use battery for charge")
            if not devices and not count:
                print("No matching USB or Bluetooth HID device visible.")
                return 1
            print("Model unverified. Use check with a wired K664.")
            return 0
        else:
            data = read_wired()
            print("Redragon Gloria Pro K664  •  model", MODEL_CODE.hex(" "))
            print(f"USB {WIRED}  •  {len(data)} settings bytes  •  marker 5A A5")
            print("SHA-256", sha256(data).hexdigest())
            if args.mode == "snapshot":
                save(args.file, data)
                print("Saved", args.file)
        return 0
    except (OSError, ValueError, DeviceError) as exc:
        print(f"K664: {exc}", file=sys.stderr)
        return 2


def entry():
    raise SystemExit(main())


if __name__ == "__main__":
    entry()

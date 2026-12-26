"""Read the connected keyboard's Linux battery report. No discovery or pairing."""
import re
from .device import DeviceError, bluetooth_nodes

SERVICE = "0000180f-0000-1000-8000-00805f9b34fb"
LEVEL = "00002a19-0000-1000-8000-00805f9b34fb"


def _identity():
    nodes = list(bluetooth_nodes())
    if len(nodes) != 1:
        raise DeviceError("Connect exactly one matching K664 over Bluetooth 5.0.")
    try:
        lines = (nodes[0] / "uevent").read_bytes().splitlines()
    except OSError:
        raise DeviceError("Bluetooth keyboard identity unavailable.") from None
    for line in lines:
        if re.fullmatch(rb"HID_UNIQ=(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}", line):
            return line.split(b"=", 1)[1].decode("ascii").lower()
    raise DeviceError("Bluetooth keyboard identity unavailable.")


def _percentage(value):
    if type(value) is not int or not 0 <= value <= 100:
        raise DeviceError("No valid keyboard battery percentage available.")
    return value


def _report(objects, address):
    matches = []
    for path, interfaces in objects.items():
        device = interfaces.get("org.bluez.Device1", {})
        if (device.get("Address", "").lower() == address
                and device.get("Connected") and device.get("ServicesResolved")
                and re.fullmatch(r"usb:v3554pfa07d[0-9a-f]{4}", device.get("Modalias", "").lower())):
            matches.append((path, interfaces))
    if len(matches) != 1:
        raise DeviceError("Could not identify one connected K664 in BlueZ.")
    path, interfaces = matches[0]
    return path, _percentage(interfaces.get("org.bluez.Battery1", {}).get("Percentage"))


def _level_path(objects, device_path):
    services = set()
    for path, interfaces in objects.items():
        service = interfaces.get("org.bluez.GattService1", {})
        if service.get("Device") == device_path and service.get("UUID") == SERVICE:
            services.add(path)
    levels = []
    for path, interfaces in objects.items():
        char = interfaces.get("org.bluez.GattCharacteristic1", {})
        if (char.get("Service") in services and char.get("UUID") == LEVEL
                and "read" in char.get("Flags", ())):
            levels.append(path)
    if len(levels) != 1:
        raise DeviceError("Could not isolate one readable keyboard battery level.")
    return levels[0]


def read_battery(verify=False):
    """Return the BlueZ percentage and optionally a fresh standard GATT read."""
    address = _identity()
    try:
        from gi.repository import Gio, GLib
    except (ImportError, ValueError):
        raise DeviceError("Bluetooth battery reporting requires python3-gi.") from None
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        objects, = bus.call_sync(
            "org.bluez", "/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects",
            None, None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None).unpack()
        device_path, reported = _report(objects, address)
        if not verify:
            return reported, None
        level = _level_path(objects, device_path)
        data, = bus.call_sync(
            "org.bluez", level, "org.bluez.GattCharacteristic1", "ReadValue",
            GLib.Variant("(a{sv})", ({},)), None,
            Gio.DBusCallFlags.NO_AUTO_START, 5000, None).unpack()
        if len(data) != 1:
            raise DeviceError("Unexpected keyboard battery response.")
        return reported, _percentage(data[0])
    except GLib.Error:
        raise DeviceError("Bluetooth battery read unavailable. Check the connection and BlueZ.") from None

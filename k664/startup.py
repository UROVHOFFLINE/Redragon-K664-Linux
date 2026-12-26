"""Per-user XDG login entry for the current checkout or zipapp."""
import os
from pathlib import Path
import sys
import tempfile

MARKER = "X-K664-Managed=true"


def config_home():
    path = Path(os.environ.get("XDG_CONFIG_HOME", ""))
    return path if path.is_absolute() else Path.home() / ".config"


def entry_path():
    return config_home() / "autostart" / "io.github.urovhoffline.K664.desktop"


def quoted(value):
    # Desktop Exec quoting is decoded after key-file backslash escapes.
    value = str(value)
    if any(ord(ch) < 32 for ch in value):
        raise ValueError("Unsupported control character in launch path")
    for ch in ('\\', '"', '$', '`'):
        value = value.replace(ch, '\\' + ch)
    return '"' + value.replace('%', '%%').replace('\\', '\\\\') + '"'


def desktop_entry():
    archive = getattr(__loader__, "archive", None)
    command = quoted(sys.executable)
    working = ""
    if archive:
        command += " " + quoted(Path(archive).resolve())
    else:
        root = Path(__file__).resolve().parents[1]
        quoted(root)  # Validate before inserting into a key-file string.
        working = "Path=" + str(root).replace("\\", "\\\\") + "\n"
        command += " -m k664"
    return ("[Desktop Entry]\nType=Application\nName=K664 Gloria Pro\n"
            "Icon=input-keyboard\nTerminal=false\n"
            f"{MARKER}\n{working}Exec={command} gui --background\n")


def enabled():
    path = entry_path()
    if path.is_symlink():
        raise ValueError("Refusing linked startup entry")
    try:
        contents = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return False
    if MARKER not in contents.splitlines():
        raise ValueError("Startup entry belongs to another installation")
    return not any(line in ("Hidden=true", "X-GNOME-Autostart-enabled=false")
                   for line in contents.splitlines())


def configure(active):
    enabled()  # Check ownership even when removing a disabled entry.
    path = entry_path()
    if not active:
        path.unlink(missing_ok=True)
        return
    contents = desktop_entry()
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(contents.encode("utf-8"))
            stream.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)

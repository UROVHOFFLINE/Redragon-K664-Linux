"""Build the single-file Linux app with runtime files and the project license."""
from pathlib import Path
import argparse
import tempfile
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
RUNTIME = {
    "LICENSE",
    "k664/__init__.py",
    "k664/__main__.py",
    "k664/battery.py",
    "k664/caps.py",
    "k664/device.py",
    "k664/gui.py",
    "k664/layout.py",
    "k664/profile.json",
    "k664/snapshot.py",
    "k664/startup.py",
    "k664/desktop.py",
}


def build(output, source=ROOT):
    source = source.resolve()
    if output.suffix != ".pyz" or output.is_symlink():
        raise ValueError("Choose a regular .pyz output path.")
    for name in RUNTIME:
        member = source / name
        if not member.is_file() or member.resolve() != member:
            raise ValueError(f"Missing or linked runtime file: {name}")
    # Use fixed timestamps, member order and permissions. Store the small
    # sources verbatim so the checksum is independent of the zlib version.
    with tempfile.TemporaryDirectory(dir=output.parent) as stage:
        archive = Path(stage) / "K664.pyz"
        with archive.open("wb") as stream:
            stream.write(b"#!/usr/bin/python3\n")
            with ZipFile(stream, "w") as package:
                package.writestr(ZipInfo("__main__.py"),
                                 b"from k664.__main__ import entry\nentry()\n")
                for name in sorted(RUNTIME):
                    package.writestr(ZipInfo(name), (source / name).read_bytes())
        archive.chmod(0o755)
        archive.replace(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=ROOT / "K664.pyz")
    args = parser.parse_args()
    build(args.output)
    print(args.output)

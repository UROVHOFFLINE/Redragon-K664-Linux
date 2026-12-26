"""Run under dbus-run-session on an isolated X display after building K664.pyz."""
import os
import subprocess
import sys
import tempfile
from unittest.mock import patch
from k664.desktop import Application, GLib
from k664 import startup


def exercise():
    assert app.window is None
    while app.caps.pending or app.caps.latest:
        yield
    assert calls == ["enable"] and app.window is None
    assert app.caps.watch is not None
    # Simulate losing the layout without a hotplug notification.
    assert app.caps.check_layout()
    app.caps.check_layout()  # The first job has not returned to GTK yet.
    while app.caps.latest:
        yield
    assert calls == ["enable", "enable"]
    calls.clear()
    child = subprocess.Popen([sys.executable, "K664.pyz", "gui"])
    while child.poll() is None:
        yield
    assert child.returncode == 0 and app.window.get_visible()
    app.login.clicked()
    assert startup.enabled()
    app.login.clicked()
    assert not startup.enabled()
    assert app.toggle.get_active()
    app.toggle.clicked()
    while app.caps.latest:
        yield
    assert not app.caps.preference.exists()
    assert app.caps.watch is None
    app.caps.check_layout()
    assert app.caps.latest is None
    app.toggle.clicked()
    while app.caps.latest:
        yield
    assert calls == ["disable", "enable"]
    assert app.caps.watch is not None
    app.caps.changed()
    app.caps.check_layout()
    assert app.caps.latest is None
    app.caps.changed()
    while app.caps.pending or app.caps.latest:
        yield
    assert calls == ["disable", "enable", "enable"]
    app.caps.changed()
    app.toggle.clicked()
    while app.caps.latest:
        yield
    assert calls == ["disable", "enable", "enable", "disable"] and not app.caps.pending
    app.window.close()
    yield
    assert not app.window.get_visible()
    app.menu.get_children()[0].activate()
    assert app.window.get_visible()
    app.menu.get_children()[1].activate()


def step():
    try:
        next(steps)
        return True
    except StopIteration:
        return False
    except BaseException as error:
        errors.append(error)
        app.quit()
        return False


def simulate(enabled):
    calls.append(enabled)
    return "Simulated mapping"


with tempfile.TemporaryDirectory() as config, patch.dict(os.environ, XDG_CONFIG_HOME=config, XDG_SESSION_TYPE="x11"):
    calls, errors = [], []
    preference = startup.config_home() / "k664" / "caps-enabled"
    preference.parent.mkdir()
    preference.touch()
    app = Application(simulate)
    steps = exercise()
    GLib.timeout_add(100, step)
    with patch("k664.gui.read_wired", side_effect=OSError("offline")):
        assert app.run(["k664", "background"]) == 0
    assert app.caps.watch is None
    if errors:
        raise errors[0]
    assert steps.gi_frame is None
print("Tray session test passed")

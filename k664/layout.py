"""Model data, for display only. No key event access."""
from importlib.resources import files
import json

PROFILE = json.loads(files('k664').joinpath('profile.json').read_text(encoding='utf-8'))
KEYS = PROFILE["keys"]
SHORTCUTS = {
    "Down": "Lower brightness", "Up": "Raise brightness",
    "Right": "Adjust effect speed", "Left": "Adjust effect speed",
    "RShift": "Cycle effects (unconfirmed)", "Enter": "Change lighting color",
    "Space": "Toggle lighting", ";": "Home",
}
NAMES = {"LShift":"Shift", "RShift":"Shift", "LCtrl":"Ctrl", "RCtrl":"Ctrl",
         "LAlt":"Alt", "RAlt":"Alt", "LWin":"Win", "CapsLock":"Caps",
         "NumLock":"Num", "Up":"↑", "Left":"←", "Right":"→", "Down":"↓",
         "PrtSc":"Prt", "FN":"Fn", "Backspace":"Backspace"}

def label(key):
    return NAMES.get(key, key.removeprefix("Num").strip())

"""SuperNaranja or SuperLimón: which character the plugin shows.

One click on the character swaps them. The name of the window, menu,
toolbar and credits changes with it, and so do the colours (orange or
yellow). The analysis is the same for both: the map is of citrus, without
telling one species from another.

The image files are used as they are; they are only scaled on screen. The
toolbar icons (icon.png, icon_limon.png) are smaller copies of the same
images.
"""

import os

PLUGIN_DIR = os.path.dirname(os.path.dirname(__file__))
FRUITS = ("naranja", "limon")
DEFAULT = "naranja"
KEY = "SuperNaranja/fruit"

NAMES = {"naranja": "SuperNaranja", "limon": "SuperLimón"}
# full name in the plugin manager and the repository
PLUGIN_NAME = "SuperNaranja y SuperLimón"
ART = {"naranja": os.path.join(PLUGIN_DIR, "art", "supernaranja.jpg"),
       "limon": os.path.join(PLUGIN_DIR, "art", "superlimon.jpg")}
ICONS = {"naranja": os.path.join(PLUGIN_DIR, "icon.png"),
         "limon": os.path.join(PLUGIN_DIR, "icon_limon.png")}
# main colour, darker shade (hover, borders) and light tint (backgrounds)
COLOURS = {
    "naranja": {"main": "#f28a14", "dark": "#c96a05", "light": "#fff1e0",
                "text": "#ffffff"},
    "limon": {"main": "#f5cc15", "dark": "#c9a400", "light": "#fffbe0",
              "text": "#2b2b2b"},
}
_listeners = []


def current():
    try:
        from qgis.core import QgsSettings
        v = QgsSettings().value(KEY, DEFAULT)
    except Exception:
        v = DEFAULT
    return v if v in FRUITS else DEFAULT


def other(fruit=None):
    return "limon" if (fruit or current()) == "naranja" else "naranja"


def name(fruit=None):
    return NAMES[fruit or current()]


def image(fruit=None):
    return ART[fruit or current()]


def icon(fruit=None):
    return ICONS[fruit or current()]


def colour(key="main", fruit=None):
    return COLOURS[fruit or current()][key]


def stylesheet(fruit=None):
    """Colours of the main window: selected tabs, buttons, progress bars
    and group titles take the colour of the fruit."""
    c = COLOURS[fruit or current()]
    return """
QTabBar::tab:selected { background: %(main)s; color: %(text)s;
    border-top-left-radius: 4px; border-top-right-radius: 4px; }
QTabBar::tab:hover:!selected { background: %(light)s; }
QPushButton { background: %(main)s; color: %(text)s; border: 1px solid
    %(dark)s; border-radius: 4px; padding: 4px 10px; }
QPushButton:hover { background: %(dark)s; color: #ffffff; }
QPushButton:disabled { background: #dddddd; color: #888888;
    border-color: #cccccc; }
QProgressBar::chunk { background: %(main)s; }
QGroupBox::title { color: %(dark)s; font-weight: 600; }
""" % c


def set_fruit(fruit):
    if fruit not in FRUITS:
        return
    from qgis.core import QgsSettings
    QgsSettings().setValue(KEY, fruit)
    for cb in list(_listeners):
        try:
            cb(fruit)
        except RuntimeError:      # widget already deleted
            _listeners.remove(cb)


def toggle():
    set_fruit(other())


def on_change(cb):
    _listeners.append(cb)


def off_change(cb):
    if cb in _listeners:
        _listeners.remove(cb)

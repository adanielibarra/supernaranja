from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction

from .core import fruit


class SuperNaranjaPlugin:
    """Toolbar, menu and window. Their name and icon follow the character
    (SuperNaranja or SuperLimón); the plugin manager always shows
    'SuperNaranja y SuperLimón'."""

    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.dialog = None
        self.toolbar = None
        self.menu = None

    @staticmethod
    def _menu_name(f=None):
        return "&" + fruit.name(f)

    def initGui(self):  # noqa: N802
        self.action = QAction(QIcon(fruit.icon()), fruit.name(),
                              self.iface.mainWindow())
        self.action.setObjectName("supernaranja_open")
        self.action.triggered.connect(lambda *_: self.run())
        self.toolbar = self.iface.addToolBar(fruit.PLUGIN_NAME)
        if self.toolbar is not None:
            self.toolbar.setObjectName("SuperNaranjaToolbar")
            self.toolbar.addAction(self.action)
        self.menu = self._menu_name()
        self.iface.addPluginToMenu(self.menu, self.action)
        self.iface.addPluginToRasterMenu(self.menu, self.action)
        self._fruit_changed(fruit.current())
        fruit.on_change(self._fruit_changed)

    def _fruit_changed(self, f):
        if self.action is None:
            return
        self.action.setIcon(QIcon(fruit.icon(f)))
        self.action.setText(fruit.name(f))
        self.action.setToolTip("%s: %s" % (fruit.name(f),
                                           "superficie de cítricos con "
                                           "Sentinel-2"))
        if self.toolbar is not None:
            self.toolbar.setWindowTitle(fruit.name(f))
        new = self._menu_name(f)
        if new != self.menu:
            self.iface.removePluginMenu(self.menu, self.action)
            self.iface.removePluginRasterMenu(self.menu, self.action)
            self.menu = new
            self.iface.addPluginToMenu(self.menu, self.action)
            self.iface.addPluginToRasterMenu(self.menu, self.action)

    def unload(self):
        fruit.off_change(self._fruit_changed)
        if self.action:
            self.iface.removePluginMenu(self.menu, self.action)
            self.iface.removePluginRasterMenu(self.menu, self.action)
        if self.toolbar is not None:
            self.toolbar.deleteLater()
            self.toolbar = None
        if self.dialog:
            for t in self.dialog.tasks():
                t.cancel()
            self.dialog.close()
            self.dialog.deleteLater()
            self.dialog = None

    def run(self, tab=0):
        from .gui.main_dialog import SuperNaranjaDialog
        if self.dialog is None:
            self.dialog = SuperNaranjaDialog(self.iface,
                                             self.iface.mainWindow())
        self.dialog.tabs.setCurrentIndex(tab or 0)
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()

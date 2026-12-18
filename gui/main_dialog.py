"""Single window: credits as a cover first, then home, 1 zone, 2 images,
3 evergreen, 4 candidates and 5 validation."""

from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QDialog, QTabWidget, QVBoxLayout

from ..core import fruit, i18n
from ..core.i18n import tr
from .candidates_tab import CandidatesTab
from .credits_tab import CreditsTab
from .evergreen_tab import EvergreenTab
from .home_tab import HomeTab
from .images_tab import ImagesTab
from .validation_tab import ValidationTab
from .zone_tab import ZoneTab

TAB_KEYS = ("tab.credits", "tab.home", "tab.zone", "tab.images", "tab.evergreen",
            "tab.candidates", "tab.validation")


class SuperNaranjaDialog(QDialog):
    def __init__(self, iface, parent=None):
        i18n.set_lang(i18n.default_lang())
        super().__init__(parent)
        self.resize(860, 960)
        self.tabs = QTabWidget()
        self.home = HomeTab(self)
        self.zone = ZoneTab(iface, self)
        self.images = ImagesTab(iface, self)
        self.evergreen = EvergreenTab(iface, self)
        self.candidates = CandidatesTab(iface, self)
        self.validation = ValidationTab(iface, self)
        self.credits = CreditsTab(self)
        self.pages = (self.credits, self.home, self.zone, self.images, self.evergreen,
                      self.candidates, self.validation)
        for w in self.pages:
            self.tabs.addTab(w, "")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.addWidget(self.tabs)

        # evergreen defaults for citrus: no conifer split, no DEM
        self.evergreen.g_con.setChecked(False)

        im = self.images
        self.zone.zoneReady.connect(self._zone_ready)
        self.zone.fw_out.fileChanged.connect(self._folder)
        im.fw_out.fileChanged.connect(self._folder)
        if im.fw_out.filePath():
            self._folder(im.fw_out.filePath())
        im.finished.connect(self._after_images)
        self.home.languageChanged.connect(self._retranslate)
        fruit.on_change(self._fruit_changed)
        self.destroyed.connect(
            lambda *_: fruit.off_change(self._fruit_changed))
        self._titles()
        self._fruit_changed()

    # same working folder in every tab
    def _folder(self, folder):
        folder = (folder or "").strip()
        if not folder:
            return
        for w in (self.zone,):
            w.set_folder(folder)
        if self.images.fw_out.filePath() != folder:
            self.images.fw_out.setFilePath(folder)
        self.evergreen.set_folder(folder)
        self.candidates.set_folder(folder)
        self.validation.set_folder(folder)

    def _zone_ready(self, path, folder):
        """The new zone becomes the area of interest of tab 2."""
        from qgis.core import QgsProject
        self._folder(folder)
        for lyr in QgsProject.instance().mapLayersByName(tr("zn.layername")):
            self.images.cb_layer.setLayer(lyr)
            self.images.chk_sel.setChecked(False)
        self.candidates.set_folder(folder)
        self.tabs.setCurrentWidget(self.images)

    def _titles(self):
        self.setWindowTitle("%s · %s" % (fruit.name(), tr("win.subtitle")))
        for n, key in enumerate(TAB_KEYS):
            self.tabs.setTabText(n, tr(key))

    def _fruit_changed(self, *_):
        self.setStyleSheet(fruit.stylesheet())
        self.setWindowIcon(QIcon(fruit.icon()))
        self.tabs.setTabIcon(0, QIcon(fruit.icon()))
        self._titles()

    def _retranslate(self, _code=None):
        self._titles()
        for w in self.pages:
            w.retranslate()

    def _after_images(self, folder):
        self._folder(folder)
        if self.images.chk_then.isChecked():
            self.tabs.setCurrentWidget(self.evergreen)
            self.evergreen.run()

    def tasks(self):
        out = [w.task for w in (self.images, self.evergreen,
                                self.candidates) if w.task]
        if self.images.conn_task:
            out.append(self.images.conn_task)
        return out

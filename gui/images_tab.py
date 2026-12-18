"""Tab 1: area, the two season windows and the Sentinel-2 composites."""

import os

from qgis.core import (QgsApplication, QgsCoordinateReferenceSystem,
                       QgsCoordinateTransform, QgsGeometry,
                       QgsMapLayerProxyModel, QgsProject, QgsSettings,
                       QgsWkbTypes)
from qgis.gui import QgsFileWidget, QgsMapLayerComboBox
from qgis.PyQt.QtCore import QDate, pyqtSignal
from qgis.PyQt.QtWidgets import (QCheckBox, QComboBox, QDateEdit,
                                 QFormLayout, QGridLayout, QGroupBox,
                                 QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                                 QPushButton, QSpinBox, QVBoxLayout, QWidget)

from ..core import composite, network, stac_client
from ..core import fruit
from ..core.compat import qenum
from ..core.grid import Grid
from ..core.i18n import tr
from ..core.task import ConnectionTask, ImagesTask
from .maplayers import add_rasters
from .translatable import Translatable
from .ui import RunBar, Sections, go_to, req_label

SETTINGS = "SuperNaranja/"
BIG_AREA_KM2 = 2500.0

# Tamaulipas: end of the dry season and end of the rains (month, day)
WINDOWS_TAMPS = {"seca": ((3, 15), (5, 15)), "lluvias": ((9, 25), (11, 10))}


def default_year():
    today = QDate.currentDate()
    end_wet = QDate(today.year(), *WINDOWS_TAMPS["lluvias"][1])
    return today.year() if today >= end_wet else today.year() - 1


class ImagesTab(QWidget, Translatable):
    finished = pyqtSignal(str)   # folder, when the composites are ready

    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.iface = iface
        self.task = None
        self.conn_task = None
        # the main window points this at the key typed in tab 3
        self.pc_key = lambda: ""
        self._build()
        self._load_settings()

    def _lbl(self, key):
        lab = QLabel()
        self._t(lab.setText, key)
        return lab

    def _date(self):
        d = QDateEdit()
        d.setCalendarPopup(True)
        d.setDisplayFormat("yyyy-MM-dd")
        return d

    # ------------------------------------------------------------- UI
    def _build(self):
        lay = QVBoxLayout(self)
        self.sections = Sections(self)
        lay.addWidget(self.sections, 1)

        # ---- 1 · area
        v = self.sections.page("im.sec.area", "im.sec.area.hint",
                               required=True)
        g = QGroupBox()
        self._t(g.setTitle, "im.aoi")
        f = QFormLayout(g)
        self.cb_layer = QgsMapLayerComboBox()
        self.cb_layer.setFilters(qenum(QgsMapLayerProxyModel, "Filter",
                                       "PolygonLayer"))
        self.chk_sel = QCheckBox()
        self._t(self.chk_sel.setText, "im.selected")
        self.lbl_area = QLabel("")
        self.lbl_area.setStyleSheet("color: gray;")
        f.addRow(req_label(self, "im.layer"), self.cb_layer)
        f.addRow("", self.chk_sel)
        f.addRow("", self.lbl_area)
        v.addWidget(g)
        v.addStretch(1)
        self.cb_layer.layerChanged.connect(self._show_area)
        self.chk_sel.toggled.connect(self._show_area)

        # ---- 2 · windows and source
        v = self.sections.page("im.sec.win", "im.sec.win.hint",
                               required=True)
        g = QGroupBox()
        self._t(g.setTitle, "im.windows")
        grid = QGridLayout(g)
        self.sp_year = QSpinBox()
        self.sp_year.setRange(2017, 2100)
        self.sp_year.setValue(default_year())
        self.btn_tamps = QPushButton()
        self._t(self.btn_tamps.setText, "im.tamps")
        self._t(self.btn_tamps.setToolTip, "im.tamps.tip")
        self.btn_tamps.clicked.connect(lambda *_: self._tamps_windows())
        self.d_dry0, self.d_dry1 = self._date(), self._date()
        self.d_wet0, self.d_wet1 = self._date(), self._date()
        grid.addWidget(self._lbl("im.year"), 0, 0)
        grid.addWidget(self.sp_year, 0, 1)
        grid.addWidget(self.btn_tamps, 0, 2, 1, 3)
        grid.addWidget(req_label(self, "win.seca"), 1, 0)
        grid.addWidget(self.d_dry0, 1, 1)
        grid.addWidget(self._lbl("im.to"), 1, 2)
        grid.addWidget(self.d_dry1, 1, 3)
        grid.addWidget(req_label(self, "win.lluvias"), 2, 0)
        grid.addWidget(self.d_wet0, 2, 1)
        grid.addWidget(self._lbl("im.to"), 2, 2)
        grid.addWidget(self.d_wet1, 2, 3)
        grid.setColumnStretch(4, 1)
        v.addWidget(g)
        self._tamps_windows()

        g = QGroupBox()
        self._t(g.setTitle, "im.source.group")
        f = QFormLayout(g)
        self.cb_coll = QComboBox()
        for k, (label, _, _) in stac_client.COLLECTIONS.items():
            self.cb_coll.addItem(tr(label), k)
        self.w_keys = QWidget()
        hk = QHBoxLayout(self.w_keys)
        hk.setContentsMargins(0, 0, 0, 0)
        self.le_key = QLineEdit()
        self.le_secret = QLineEdit()
        self.le_secret.setEchoMode(QLineEdit.EchoMode.Password)
        self._t(self.le_key.setPlaceholderText, "im.cdse.key")
        self._t(self.le_secret.setPlaceholderText, "im.cdse.secret")
        lk = QLabel()
        lk.setOpenExternalLinks(True)
        self._t(lk.setText, "im.cdse.link", network.CDSE_KEY_PAGE)
        hk.addWidget(self.le_key, 1)
        hk.addWidget(self.le_secret, 1)
        hk.addWidget(lk)
        self.lbl_keys = req_label(self, "im.cdse")
        self.sp_cloud = QSpinBox()
        self.sp_cloud.setRange(0, 100)
        self.sp_cloud.setValue(60)
        self.sp_cloud.setSuffix(" %")
        self._t(self.sp_cloud.setToolTip, "im.cloud.tip")
        self.sp_clear = QSpinBox()
        self.sp_clear.setRange(0, 100)
        self.sp_clear.setValue(40)
        self.sp_clear.setSuffix(" %")
        self._t(self.sp_clear.setToolTip, "im.clear.tip")
        f.addRow(req_label(self, "im.source"), self.cb_coll)
        f.addRow(self.lbl_keys, self.w_keys)
        f.addRow(self._lbl("im.cloud"), self.sp_cloud)
        f.addRow(self._lbl("im.clear"), self.sp_clear)
        self.btn_test = QPushButton()
        self._t(self.btn_test.setText, "ct.button")
        self._t(self.btn_test.setToolTip, "ct.button.tip")
        self.btn_test.clicked.connect(lambda *_: self.test_connection())
        f.addRow(self.btn_test)
        v.addWidget(g)
        v.addStretch(1)
        self.cb_coll.currentIndexChanged.connect(self._source_changed)
        self._source_changed()

        # ---- 3 · indices and output
        v = self.sections.page("im.sec.out", "im.sec.out.hint",
                               required=True)
        g = QGroupBox()
        self._t(g.setTitle, "im.indices")
        gl = QGridLayout(g)
        self.ix_checks = {}
        for i, (name, (_, bands, key)) in enumerate(
                composite.INDICES.items()):
            c = QCheckBox(name)
            self._t(c.setToolTip, key)
            c.setChecked(name in composite.DEFAULT_INDICES)
            self.ix_checks[name] = c
            gl.addWidget(c, i // 4, i % 4)
        v.addWidget(g)
        g = QGroupBox()
        self._t(g.setTitle, "im.output")
        vo = QVBoxLayout(g)
        row = QHBoxLayout()
        self.fw_out = QgsFileWidget()
        self.fw_out.setStorageMode(qenum(QgsFileWidget, "StorageMode",
                                         "GetDirectory"))
        row.addWidget(req_label(self, "im.outdir"))
        row.addWidget(self.fw_out, 1)
        vo.addLayout(row)
        self.chk_add = QCheckBox()
        self._t(self.chk_add.setText, "im.addmap")
        self.chk_add.setChecked(True)
        self.chk_then = QCheckBox()
        self._t(self.chk_then.setText, "im.then")
        self.chk_then.setChecked(True)
        vo.addWidget(self.chk_add)
        vo.addWidget(self.chk_then)
        v.addWidget(g)
        v.addStretch(1)

        self.bar = RunBar(self, lay, "im.run", self.run, self.cancel)
        self._show_area()

    # ------------------------------------------------------------ misc
    def _tamps_windows(self):
        y = self.sp_year.value()
        (a, b), (c, d) = WINDOWS_TAMPS["seca"], WINDOWS_TAMPS["lluvias"]
        self.d_dry0.setDate(QDate(y, *a))
        self.d_dry1.setDate(QDate(y, *b))
        self.d_wet0.setDate(QDate(y, *c))
        self.d_wet1.setDate(QDate(y, *d))

    def _source_changed(self, *_):
        cdse = stac_client.SOURCE_OF.get(self.cb_coll.currentData()) == "cdse"
        self.w_keys.setVisible(cdse)
        self.lbl_keys.setVisible(cdse)

    def _retranslate_extra(self):
        self.sections.retranslate()
        for i in range(self.cb_coll.count()):
            self.cb_coll.setItemText(i, tr(stac_client.COLLECTIONS[
                self.cb_coll.itemData(i)][0]))
        self._show_area()

    def _load_settings(self):
        s = QgsSettings()
        self.fw_out.setFilePath(s.value(SETTINGS + "out_dir", ""))
        self.sp_cloud.setValue(int(s.value(SETTINGS + "max_cloud", 60)))
        self.sp_clear.setValue(int(s.value(SETTINGS + "min_clear", 40)))

    def _save_settings(self):
        s = QgsSettings()
        s.setValue(SETTINGS + "out_dir", self.fw_out.filePath())
        s.setValue(SETTINGS + "max_cloud", self.sp_cloud.value())
        s.setValue(SETTINGS + "min_clear", self.sp_clear.value())

    def windows(self):
        f = "yyyy-MM-dd"
        return {"seca": (self.d_dry0.date().toString(f),
                         self.d_dry1.date().toString(f)),
                "lluvias": (self.d_wet0.date().toString(f),
                            self.d_wet1.date().toString(f))}

    def indices(self):
        return [k for k, c in self.ix_checks.items() if c.isChecked()]

    def gdal_opts(self):
        src = stac_client.SOURCE_OF.get(self.cb_coll.currentData(),
                                        "earth-search")
        return network.gdal_options(src, self.le_key.text(),
                                    self.le_secret.text())

    # ------------------------------------------------------------ AOI
    def aoi_wkt_4326(self):
        layer = self.cb_layer.currentLayer()
        if layer is None:
            raise ValueError(tr("err.nolayer"))
        feats = (layer.selectedFeatures() if self.chk_sel.isChecked()
                 else list(layer.getFeatures()))
        geoms = [f.geometry() for f in feats
                 if f.hasGeometry() and not f.geometry().isEmpty()]
        if not geoms:
            raise ValueError(tr("err.nogeom"))
        g = QgsGeometry.unaryUnion(geoms)
        if g.type() != qenum(QgsWkbTypes, "GeometryType",
                             "PolygonGeometry"):
            raise ValueError(tr("err.notpoly"))
        xf = QgsCoordinateTransform(
            layer.crs(), QgsCoordinateReferenceSystem("EPSG:4326"),
            QgsProject.instance())
        g.transform(xf)
        return g.asWkt()

    def _show_area(self, *_):
        try:
            grid = Grid.from_aoi(self.aoi_wkt_4326())
            self.lbl_area.setText(tr("im.area", grid.area_km2, grid.epsg,
                                     grid.width, grid.height))
        except Exception:
            self.lbl_area.setText("")

    # ------------------------------------------------------ connection
    def test_connection(self):
        try:
            grid = Grid.from_aoi(self.aoi_wkt_4326())
        except Exception:
            # no area yet: a small box at Ciudad Victoria
            grid = Grid.from_aoi("POLYGON((-99.20 23.70,-99.10 23.70,"
                                 "-99.10 23.80,-99.20 23.80,-99.20 23.70))")
        today = QDate.currentDate()
        opts = self.gdal_opts()
        self.bar.msg(tr("ct.start", network.describe(opts)))
        self.conn_task = ConnectionTask(
            grid, today.addDays(-60).toString("yyyy-MM-dd"),
            today.toString("yyyy-MM-dd"), self.cb_coll.currentData(), opts,
            self.pc_key())
        self.conn_task.message.connect(self.bar.msg)
        self.conn_task.taskCompleted.connect(self._test_done)
        self.conn_task.taskTerminated.connect(self._test_done)
        self.btn_test.setEnabled(False)
        QgsApplication.taskManager().addTask(self.conn_task)

    def _test_done(self):
        self.btn_test.setEnabled(True)
        t, self.conn_task = self.conn_task, None
        if t is None:
            return
        if t.error:
            self.bar.msg(tr("err.run", t.error))
            return
        res = t.result or []
        good = res and all(ok for ok, _ in res)
        self.bar.msg(tr("ct.good") if good else tr("ct.bad"))

    # ------------------------------------------------------------ run
    def run(self):
        try:
            grid = Grid.from_aoi(self.aoi_wkt_4326())
        except ValueError as e:
            go_to(self.sections, 0, self.cb_layer)
            QMessageBox.warning(self, fruit.name(), str(e))
            return
        w = self.windows()
        for k, (a, b) in w.items():
            if a > b:
                go_to(self.sections, 1, self.d_dry0 if k == "seca"
                      else self.d_wet0)
                QMessageBox.warning(self, fruit.name(), tr("err.dates"))
                return
        ix = self.indices()
        if not any(i in ix for i in composite.GREEN_INDICES):
            go_to(self.sections, 2, self.ix_checks["OSAVI"])
            QMessageBox.warning(self, fruit.name(), tr("err.nogreen"))
            return
        folder = self.fw_out.filePath().strip()
        if not folder:
            go_to(self.sections, 2, self.fw_out)
            QMessageBox.warning(self, fruit.name(), tr("err.nofolder"))
            return
        old = Grid.load(folder)
        if old is not None and not grid.same_as(old):
            go_to(self.sections, 2, self.fw_out)
            QMessageBox.warning(self, fruit.name(), tr("pl.othergrid", folder))
            return
        if grid.area_km2 > BIG_AREA_KM2:
            # DN of 6 bands at 2 bytes, about half after compression
            gb_pass = grid.area_km2 * 1e4 * 6 * 2 * 0.5 / 1e9
            ans = QMessageBox.question(
                self, fruit.name(), tr("im.big", grid.area_km2, gb_pass))
            if ans != QMessageBox.StandardButton.Yes:
                return
        os.makedirs(folder, exist_ok=True)
        self._save_settings()
        opts = self.gdal_opts()
        self.bar.msg(tr("im.start", grid.area_km2, grid.epsg,
                        network.describe(opts)))
        self.task = ImagesTask(
            grid, folder, windows=w,
            collection_key=self.cb_coll.currentData(),
            max_cloud=self.sp_cloud.value(),
            min_clear=self.sp_clear.value() / 100.0, indices=ix,
            post_json=stac_client.qgis_post_json, gdal_opts=opts)
        self.task.message.connect(self.bar.msg)
        self.task.progressChanged.connect(
            lambda p: self.bar.progress.setValue(int(p)))
        self.task.taskCompleted.connect(self._done)
        self.task.taskTerminated.connect(self._done)
        self.bar.busy(True)
        QgsApplication.taskManager().addTask(self.task)

    def cancel(self):
        if self.task:
            self.task.cancel()

    def _done(self):
        self.bar.busy(False)
        t, self.task = self.task, None
        if t is None:
            return
        if t.error:
            self.bar.msg(tr("err.run", t.error))
            QMessageBox.critical(self, fruit.name(), t.error)
            return
        if t.result is None:
            self.bar.msg(tr("cancelled"))
            return
        folder = t.folder
        paths = []
        for win in ("seca", "lluvias"):
            paths += list(t.result["composites"].get(win, {}).values())
        self.bar.msg(tr("im.done", len(paths), folder))
        if self.chk_add.isChecked():
            add_rasters(paths, checked_last=False)
        self.finished.emit(folder)

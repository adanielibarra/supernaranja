"""Tab 4: citrus candidates. Evergreen classes of tab 3 inside the search
zone, clumps smaller than the minimum size removed, polygons with their
area, hectares per municipality and a button to follow them in CitriSat."""

import glob
import os
import tempfile

from qgis.core import (QgsApplication, QgsMapLayerProxyModel, QgsProject,
                       QgsRasterLayer, QgsVectorFileWriter, QgsVectorLayer)
from qgis.gui import QgsFieldComboBox, QgsFileWidget, QgsMapLayerComboBox
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtGui import QColor, QDesktopServices
from qgis.PyQt.QtWidgets import (QCheckBox, QDoubleSpinBox, QFormLayout,
                                 QGroupBox, QHBoxLayout, QLabel, QMessageBox,
                                 QPushButton, QVBoxLayout, QWidget)

from ..core import classify, fruit
from ..core.compat import qenum
from ..core.i18n import num, tr
from ..core.task import CandidatesTask
from .translatable import Translatable
from .ui import RunBar, Sections, go_to, hint, req_label
from .zone_tab import zone_path

CITRISAT_PAGE = "https://plugins.qgis.org/plugins/citrisat/"
# evergreen classes of tab 3 that can count as citrus
CLASS_CHOICES = (
    ("cn.cls.broad", (classify.EVERGREEN,), True),
    ("cn.cls.conifer", (classify.CONIFER, classify.CONIFER_SHADE), False),
)


class CandidatesTab(QWidget, Translatable):
    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.iface = iface
        self.task = None
        self.last = None
        self._build()

    def _lbl(self, key):
        lab = QLabel()
        self._t(lab.setText, key)
        return lab

    def _build(self):
        lay = QVBoxLayout(self)
        self.sections = Sections(self)
        lay.addWidget(self.sections, 1)

        # ---- 1 · data
        v = self.sections.page("cn.sec.data", "cn.sec.data.hint",
                               required=True)
        g = QGroupBox()
        f = QFormLayout(g)
        self.fw_folder = QgsFileWidget()
        self.fw_folder.setStorageMode(qenum(QgsFileWidget, "StorageMode",
                                            "GetDirectory"))
        self.fw_folder.fileChanged.connect(self._find_inputs)
        self.fw_cls = QgsFileWidget()
        self.fw_cls.setFilter("GeoTIFF (*.tif)")
        self.fw_zone = QgsFileWidget()
        self.fw_zone.setFilter("GeoPackage (*.gpkg)")
        f.addRow(req_label(self, "ev.folder"), self.fw_folder)
        f.addRow(req_label(self, "cn.cls"), self.fw_cls)
        f.addRow(req_label(self, "cn.zone"), self.fw_zone)
        v.addWidget(g)
        v.addStretch(1)

        # ---- 2 · rule
        v = self.sections.page("cn.sec.rule", "cn.sec.rule.hint")
        g = QGroupBox()
        f = QFormLayout(g)
        self.chk_cls = []
        for key, _vals, on in CLASS_CHOICES:
            c = QCheckBox()
            self._t(c.setText, key)
            c.setChecked(on)
            self.chk_cls.append(c)
            f.addRow(c)
        self.sp_min = QDoubleSpinBox()
        self.sp_min.setRange(0.01, 100)
        self.sp_min.setDecimals(2)
        self.sp_min.setSingleStep(0.1)
        self.sp_min.setValue(0.5)
        self.sp_min.setSuffix(" ha")
        self._t(self.sp_min.setToolTip, "cn.min.tip")
        f.addRow(self._lbl("cn.min"), self.sp_min)
        v.addWidget(g)
        v.addWidget(hint(self, "cn.rule.note"))
        v.addStretch(1)

        # ---- 3 · areas per group
        v = self.sections.page("cn.sec.group", "cn.sec.group.hint")
        self.g_group = QGroupBox()
        self.g_group.setCheckable(True)
        self.g_group.setChecked(False)
        self._t(self.g_group.setTitle, "cn.group")
        f = QFormLayout(self.g_group)
        self.cb_group = QgsMapLayerComboBox()
        self.cb_group.setFilters(qenum(QgsMapLayerProxyModel, "Filter",
                                       "PolygonLayer"))
        self.cb_gfield = QgsFieldComboBox()
        self.cb_gfield.setLayer(self.cb_group.currentLayer())
        self.cb_group.layerChanged.connect(self.cb_gfield.setLayer)
        f.addRow(self._lbl("cn.group.layer"), self.cb_group)
        f.addRow(self._lbl("cn.group.field"), self.cb_gfield)
        v.addWidget(self.g_group)
        v.addStretch(1)

        # follow-up, always visible
        h = QHBoxLayout()
        self.lbl_sum = QLabel("")
        self.lbl_sum.setWordWrap(True)
        self.btn_citrisat = QPushButton()
        self._t(self.btn_citrisat.setText, "cn.citrisat")
        self._t(self.btn_citrisat.setToolTip, "cn.citrisat.tip")
        self.btn_citrisat.clicked.connect(lambda *_: self.open_citrisat())
        self.btn_citrisat.setEnabled(False)
        h.addWidget(self.lbl_sum, 2)
        h.addWidget(self.btn_citrisat, 1)
        lay.addLayout(h)
        self.bar = RunBar(self, lay, "cn.run", self.run, self.cancel)

    def _retranslate_extra(self):
        self.sections.retranslate()

    # ------------------------------------------------------------ inputs
    def set_folder(self, folder):
        if folder and folder != self.fw_folder.filePath():
            self.fw_folder.setFilePath(folder)
        self._find_inputs()

    def _find_inputs(self, *_):
        folder = self.fw_folder.filePath().strip()
        if not folder:
            return
        found = sorted(glob.glob(os.path.join(folder, "resultados",
                                              "perennes_*.tif")),
                       key=os.path.getmtime)
        found = [p for p in found if "metrics" not in os.path.basename(p)]
        if found:
            self.fw_cls.setFilePath(found[-1])
        if os.path.exists(zone_path(folder)):
            self.fw_zone.setFilePath(zone_path(folder))

    def _group_file(self):
        """The group layer written to a temporary GeoPackage (GDAL then
        reads it whatever its provider)."""
        lyr = self.cb_group.currentLayer()
        tmp = os.path.join(tempfile.mkdtemp(prefix="supernaranja_"),
                           "grupos.gpkg")
        opts = QgsVectorFileWriter.SaveVectorOptions()
        opts.driverName = "GPKG"
        opts.attributes = [lyr.fields().indexOf(
            self.cb_gfield.currentField())]
        err = QgsVectorFileWriter.writeAsVectorFormatV3(
            lyr, tmp, QgsProject.instance().transformContext(), opts)
        if err[0] != qenum(QgsVectorFileWriter, "WriterError", "NoError"):
            raise ValueError(err[1])
        return tmp

    # ------------------------------------------------------------ run
    def run(self):
        folder = self.fw_folder.filePath().strip()
        cls = self.fw_cls.filePath().strip()
        zone = self.fw_zone.filePath().strip()
        if not folder or not os.path.isdir(folder):
            go_to(self.sections, 0, self.fw_folder)
            QMessageBox.warning(self, fruit.name(), tr("err.nofolder"))
            return
        if not os.path.exists(cls):
            go_to(self.sections, 0, self.fw_cls)
            QMessageBox.warning(self, fruit.name(), tr("cn.nocls"))
            return
        if not os.path.exists(zone):
            go_to(self.sections, 0, self.fw_zone)
            QMessageBox.warning(self, fruit.name(), tr("cn.nozone"))
            return
        values = [v for c, (_k, vals, _on) in zip(self.chk_cls,
                                                   CLASS_CHOICES)
                  if c.isChecked() for v in vals]
        if not values:
            go_to(self.sections, 1, self.chk_cls[0])
            QMessageBox.warning(self, fruit.name(), tr("cn.noclass"))
            return
        gpath = gfield = None
        if self.g_group.isChecked():
            if (self.cb_group.currentLayer() is None
                    or not self.cb_gfield.currentField()):
                go_to(self.sections, 2, self.cb_group)
                QMessageBox.warning(self, fruit.name(), tr("cn.nogroup"))
                return
            try:
                gpath = self._group_file()
            except Exception as e:
                QMessageBox.critical(self, fruit.name(), str(e))
                return
            gfield = self.cb_gfield.currentField()
        self.task = CandidatesTask(cls, zone, folder, values,
                                   self.sp_min.value(), gpath, gfield)
        self.task.message.connect(self.bar.msg)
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
        r = self.last = t.result
        self.bar.msg(tr("cn.done", r["n"], num(r["ha"], 1),
                        num(r["zone_ha"], 0)))
        if r.get("groups"):
            for k, v in r["groups"]:
                self.bar.msg("  %s: %s ha" % (k, num(v, 1)))
            self.bar.msg(tr("cn.csv", r["groups_csv"]))
        self.lbl_sum.setText(tr("cn.sum", num(r["ha"], 1), r["n"]))
        self._add_layers(r)
        self.btn_citrisat.setEnabled(True)

    def _add_layers(self, r):
        prj = QgsProject.instance()
        root = prj.layerTreeRoot()
        grp = root.findGroup("SuperNaranja") or root.insertGroup(
            0, "SuperNaranja")
        name = tr("cn.layername")
        for old in prj.mapLayersByName(name):
            prj.removeMapLayer(old.id())
        for old in prj.mapLayers().values():
            if os.path.normpath(old.source().split("|")[0]) == \
                    os.path.normpath(r["raster"]):
                prj.removeMapLayer(old.id())
        ras = QgsRasterLayer(r["raster"], tr("cn.rastername"))
        if ras.isValid():
            prj.addMapLayer(ras, False)
            grp.insertLayer(0, ras).setItemVisibilityChecked(False)
        lyr = QgsVectorLayer(r["polygons"] + "|layername=candidatos", name,
                             "ogr")
        if lyr.isValid():
            try:
                sym = lyr.renderer().symbol()
                c = QColor(fruit.colour("main"))
                c.setAlpha(170)
                sym.setColor(c)
                sym.symbolLayer(0).setStrokeColor(QColor(fruit.colour("dark")))
            except AttributeError:
                pass
            prj.addMapLayer(lyr, False)
            grp.insertLayer(0, lyr)
            self.iface.setActiveLayer(lyr)

    def open_citrisat(self):
        """CitriSat follows the candidate polygons plot by plot (field
        'id'). Opens it if it is installed; otherwise its page."""
        try:
            from qgis import utils
            plug = utils.plugins.get("citrisat")
        except Exception:
            plug = None
        if plug is None:
            QMessageBox.information(self, fruit.name(),
                                    tr("cn.nocitrisat"))
            QDesktopServices.openUrl(QUrl(CITRISAT_PAGE))
            return
        QMessageBox.information(self, fruit.name(), tr("cn.citrisat.how"))
        plug.run()

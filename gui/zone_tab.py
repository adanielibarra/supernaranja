"""Tab 1: the search zone. The permanent-crop layer (or any polygon layer),
optionally only some of its classes, with a margin around it, optionally
clipped to other polygons (municipalities). The zone is saved in the working
folder and handed to tab 2 as its area of interest."""

import os

from qgis.core import (QgsCoordinateReferenceSystem, QgsCoordinateTransform,
                       QgsFeature, QgsField, QgsGeometry, QgsMapLayerProxyModel,
                       QgsProject, QgsVectorFileWriter, QgsVectorLayer)
from qgis.gui import QgsFieldComboBox, QgsFileWidget, QgsMapLayerComboBox
from qgis.PyQt.QtCore import pyqtSignal
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (QCheckBox, QDoubleSpinBox, QFormLayout,
                                 QGroupBox, QHBoxLayout, QLabel, QLineEdit,
                                 QMessageBox, QPushButton, QVBoxLayout,
                                 QWidget)

try:
    from qgis.PyQt.QtCore import QMetaType
    STRING = QMetaType.Type.QString
except (ImportError, AttributeError):          # Qt5
    from qgis.PyQt.QtCore import QVariant
    STRING = QVariant.String

from ..core import fruit
from ..core.compat import qenum
from ..core.grid import utm_epsg
from ..core.i18n import num, tr
from .translatable import Translatable
from .ui import Sections, go_to, hint, legend, req_label

ZONE_FILE = os.path.join("zona", "zona.gpkg")


def zone_path(folder):
    return os.path.join(folder, ZONE_FILE)


def _geoms(layer, selected, field=None, values=None):
    feats = layer.selectedFeatures() if selected else layer.getFeatures()
    out = []
    for f in feats:
        if field and values:
            if str(f[field]).strip() not in values:
                continue
        g = QgsGeometry(f.geometry())
        if g and not g.isEmpty():
            out.append(g)
    return out


class ZoneTab(QWidget, Translatable):
    zoneReady = pyqtSignal(str, str)   # gpkg path, folder

    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.iface = iface
        self._build()

    def _lbl(self, key):
        lab = QLabel()
        self._t(lab.setText, key)
        return lab

    def _build(self):
        lay = QVBoxLayout(self)
        self.sections = Sections(self)
        lay.addWidget(self.sections, 1)

        # ---- 1 · crops
        v = self.sections.page("zn.sec.crops", "zn.sec.crops.hint",
                               required=True)
        g = QGroupBox()
        f = QFormLayout(g)
        self.cb_layer = QgsMapLayerComboBox()
        self.cb_layer.setFilters(qenum(QgsMapLayerProxyModel, "Filter",
                                       "PolygonLayer"))
        self.chk_sel = QCheckBox()
        self._t(self.chk_sel.setText, "im.selected")
        self.cb_field = QgsFieldComboBox()
        self.cb_field.setAllowEmptyFieldName(True)
        self.cb_field.setLayer(self.cb_layer.currentLayer())
        self.cb_layer.layerChanged.connect(self._layer_changed)
        self.le_values = QLineEdit()
        self._t(self.le_values.setPlaceholderText, "zn.values.ph")
        self.lbl_classes = QLabel("")
        self.lbl_classes.setWordWrap(True)
        self.lbl_classes.setStyleSheet("color: gray;")
        self.cb_field.fieldChanged.connect(self._show_classes)
        f.addRow(req_label(self, "zn.layer"), self.cb_layer)
        f.addRow("", self.chk_sel)
        f.addRow(self._lbl("zn.field"), self.cb_field)
        f.addRow(self._lbl("zn.values"), self.le_values)
        f.addRow("", self.lbl_classes)
        v.addWidget(g)
        v.addStretch(1)

        # ---- 2 · margin and clip
        v = self.sections.page("zn.sec.margin", "zn.sec.margin.hint")
        g = QGroupBox()
        f = QFormLayout(g)
        self.sp_buf = QDoubleSpinBox()
        self.sp_buf.setRange(0, 10000)
        self.sp_buf.setDecimals(0)
        self.sp_buf.setSingleStep(50)
        self.sp_buf.setValue(250)
        self.sp_buf.setSuffix(" m")
        self._t(self.sp_buf.setToolTip, "zn.buf.tip")
        f.addRow(self._lbl("zn.buf"), self.sp_buf)
        v.addWidget(g)
        self.g_clip = QGroupBox()
        self.g_clip.setCheckable(True)
        self.g_clip.setChecked(False)
        self._t(self.g_clip.setTitle, "zn.clip")
        f = QFormLayout(self.g_clip)
        self.cb_clip = QgsMapLayerComboBox()
        self.cb_clip.setFilters(qenum(QgsMapLayerProxyModel, "Filter",
                                      "PolygonLayer"))
        self.chk_clip_sel = QCheckBox()
        self._t(self.chk_clip_sel.setText, "zn.clip.sel")
        self.chk_clip_sel.setChecked(True)
        f.addRow(self._lbl("zn.clip.layer"), self.cb_clip)
        f.addRow("", self.chk_clip_sel)
        v.addWidget(self.g_clip)
        v.addWidget(hint(self, "zn.clip.hint"))
        v.addStretch(1)

        # ---- 3 · folder
        v = self.sections.page("zn.sec.folder", "zn.sec.folder.hint",
                               required=True)
        g = QGroupBox()
        f = QFormLayout(g)
        self.fw_out = QgsFileWidget()
        self.fw_out.setStorageMode(qenum(QgsFileWidget, "StorageMode",
                                         "GetDirectory"))
        f.addRow(req_label(self, "zn.folder"), self.fw_out)
        v.addWidget(g)
        v.addStretch(1)

        h = QHBoxLayout()
        self.btn_run = QPushButton()
        self._t(self.btn_run.setText, "zn.run")
        self.btn_run.clicked.connect(lambda *_: self.run())
        h.addStretch(1)
        h.addWidget(self.btn_run, 1)
        lay.addLayout(h)
        lay.addWidget(legend(self))
        self.lbl_result = QLabel("")
        self.lbl_result.setWordWrap(True)
        lay.addWidget(self.lbl_result)
        self._guess_field()

    # ------------------------------------------------------------ helpers
    def _layer_changed(self, layer):
        self.cb_field.setLayer(layer)
        self._guess_field()

    def _guess_field(self):
        lyr = self.cb_layer.currentLayer()
        if lyr is None:
            return
        names = [f.name() for f in lyr.fields()]
        for cand in ("uso_clave", "USO_CLAVE", "clave", "CLAVE"):
            if cand in names:
                self.cb_field.setField(cand)
                return

    def _show_classes(self, *_):
        lyr, fld = self.cb_layer.currentLayer(), self.cb_field.currentField()
        if lyr is None or not fld:
            self.lbl_classes.setText("")
            return
        idx = lyr.fields().indexOf(fld)
        vals = sorted(str(x) for x in lyr.uniqueValues(idx, 30))
        self.lbl_classes.setText(tr("zn.classes", ", ".join(vals)))

    def _retranslate_extra(self):
        self.sections.retranslate()
        self._show_classes()

    def folder(self):
        return self.fw_out.filePath().strip()

    def set_folder(self, folder):
        if folder and folder != self.folder():
            self.fw_out.setFilePath(folder)

    # ------------------------------------------------------------ run
    def run(self):
        lyr = self.cb_layer.currentLayer()
        if lyr is None:
            go_to(self.sections, 0, self.cb_layer)
            QMessageBox.warning(self, fruit.name(), tr("err.nolayer"))
            return
        folder = self.folder()
        if not folder:
            go_to(self.sections, 2, self.fw_out)
            QMessageBox.warning(self, fruit.name(), tr("err.nofolder"))
            return
        field = self.cb_field.currentField()
        values = {x.strip() for x in self.le_values.text().split(",")
                  if x.strip()}
        geoms = _geoms(lyr, self.chk_sel.isChecked(), field, values)
        if not geoms:
            QMessageBox.warning(self, fruit.name(), tr("zn.empty"))
            return
        # metric CRS: UTM zone of the centre
        wgs = QgsCoordinateReferenceSystem("EPSG:4326")
        ctx = QgsProject.instance().transformContext()
        to_wgs = QgsCoordinateTransform(lyr.crs(), wgs, ctx)
        union = QgsGeometry.unaryUnion(geoms)
        c = QgsGeometry(union.centroid())
        c.transform(to_wgs)
        p = c.asPoint()
        utm = QgsCoordinateReferenceSystem("EPSG:%d" % utm_epsg(p.x(), p.y()))
        union.transform(QgsCoordinateTransform(lyr.crs(), utm, ctx))
        zone = union.buffer(self.sp_buf.value(), 8) \
            if self.sp_buf.value() > 0 else union
        if self.g_clip.isChecked():
            cl = self.cb_clip.currentLayer()
            if cl is None:
                go_to(self.sections, 1, self.cb_clip)
                QMessageBox.warning(self, fruit.name(), tr("zn.noclip"))
                return
            cg = _geoms(cl, self.chk_clip_sel.isChecked()
                        and cl.selectedFeatureCount() > 0)
            if not cg:
                QMessageBox.warning(self, fruit.name(), tr("zn.noclip"))
                return
            cu = QgsGeometry.unaryUnion(cg)
            cu.transform(QgsCoordinateTransform(cl.crs(), utm, ctx))
            zone = zone.intersection(cu)
        zone = zone.makeValid()
        if zone.isEmpty():
            QMessageBox.warning(self, fruit.name(), tr("zn.empty"))
            return
        ha = zone.area() / 1e4

        mem = QgsVectorLayer("MultiPolygon?crs=%s" % utm.authid(), "zona",
                             "memory")
        pr = mem.dataProvider()
        pr.addAttributes([QgsField("origen", STRING)])
        mem.updateFields()
        feat = QgsFeature(mem.fields())
        feat.setGeometry(zone)
        feat.setAttributes([lyr.name()])
        pr.addFeatures([feat])
        path = zone_path(folder)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        opts = QgsVectorFileWriter.SaveVectorOptions()
        opts.driverName = "GPKG"
        opts.layerName = "zona"
        err = QgsVectorFileWriter.writeAsVectorFormatV3(
            mem, path, ctx, opts)
        if err[0] != qenum(QgsVectorFileWriter, "WriterError", "NoError"):
            QMessageBox.critical(self, fruit.name(), str(err[1]))
            return
        name = tr("zn.layername")
        for old in QgsProject.instance().mapLayersByName(name):
            QgsProject.instance().removeMapLayer(old.id())
        out = QgsVectorLayer(path + "|layername=zona", name, "ogr")
        try:
            sym = out.renderer().symbol()
            sym.setColor(QColor(0, 0, 0, 0))
            sym.symbolLayer(0).setStrokeColor(QColor(fruit.colour("dark")))
            sym.symbolLayer(0).setStrokeWidth(0.6)
        except AttributeError:      # other renderer: keep its default
            pass
        QgsProject.instance().addMapLayer(out)
        self.lbl_result.setText(tr("zn.done", num(ha, 0), path))
        self.zoneReady.emit(path, folder)

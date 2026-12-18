"""Tab 5: validation. Stratified random points (candidates / rest of the
zone) to label by eye on high-resolution imagery, then accuracy and the
area of citrus with its 95 % interval."""

import os

from qgis.core import (QgsEditorWidgetSetup, QgsProject, QgsVectorLayer)
from qgis.gui import QgsFileWidget
from qgis.PyQt.QtWidgets import (QFormLayout, QGroupBox,
                                 QLabel, QMessageBox, QPlainTextEdit,
                                 QPushButton, QSpinBox, QVBoxLayout, QWidget)

from ..core import candidates, fruit
from ..core.compat import qenum
from ..core.i18n import lang, num, tr
from .translatable import Translatable
from .ui import Sections, go_to, hint, req_label


def _pct(v):
    return "–" if v != v else num(100 * v, 1) + " %"


class ValidationTab(QWidget, Translatable):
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

        # ---- 1 · sample
        v = self.sections.page("va.sec.sample", "va.sec.sample.hint",
                               required=True)
        g = QGroupBox()
        f = QFormLayout(g)
        self.fw_folder = QgsFileWidget()
        self.fw_folder.setStorageMode(qenum(QgsFileWidget, "StorageMode",
                                            "GetDirectory"))
        self.sp_cand = QSpinBox()
        self.sp_cand.setRange(10, 2000)
        self.sp_cand.setValue(100)
        self.sp_rest = QSpinBox()
        self.sp_rest.setRange(0, 2000)
        self.sp_rest.setValue(100)
        self._t(self.sp_rest.setToolTip, "va.rest.tip")
        self.sp_seed = QSpinBox()
        self.sp_seed.setRange(1, 999999)
        self.sp_seed.setValue(2026)
        self._t(self.sp_seed.setToolTip, "va.seed.tip")
        f.addRow(req_label(self, "ev.folder"), self.fw_folder)
        f.addRow(self._lbl("va.ncand"), self.sp_cand)
        f.addRow(self._lbl("va.nrest"), self.sp_rest)
        f.addRow(self._lbl("va.seed"), self.sp_seed)
        v.addWidget(g)
        self.btn_sample = QPushButton()
        self._t(self.btn_sample.setText, "va.make")
        self.btn_sample.clicked.connect(lambda *_: self.make_sample())
        v.addWidget(self.btn_sample)
        v.addWidget(hint(self, "va.howto"))
        v.addStretch(1)

        # ---- 2 · results
        v = self.sections.page("va.sec.acc", "va.sec.acc.hint")
        g = QGroupBox()
        f = QFormLayout(g)
        self.fw_sample = QgsFileWidget()
        self.fw_sample.setFilter("GeoPackage (*.gpkg)")
        f.addRow(req_label(self, "va.sample"), self.fw_sample)
        v.addWidget(g)
        self.btn_acc = QPushButton()
        self._t(self.btn_acc.setText, "va.compute")
        self.btn_acc.clicked.connect(lambda *_: self.compute())
        v.addWidget(self.btn_acc)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        v.addWidget(self.out, 1)
        v.addWidget(hint(self, "va.ref"))

    def _retranslate_extra(self):
        self.sections.retranslate()

    def set_folder(self, folder):
        if folder and folder != self.fw_folder.filePath():
            self.fw_folder.setFilePath(folder)
        p = os.path.join(folder or "", "candidatos",
                         "muestra_validacion.gpkg")
        if folder and os.path.exists(p):
            self.fw_sample.setFilePath(p)

    # ------------------------------------------------------------ sample
    def make_sample(self):
        folder = self.fw_folder.filePath().strip()
        tif = os.path.join(folder, "candidatos", "candidatos.tif")
        if not folder or not os.path.exists(tif):
            go_to(self.sections, 0, self.fw_folder)
            QMessageBox.warning(self, fruit.name(), tr("va.nocand"))
            return
        gp = os.path.join(folder, "candidatos", "muestra_validacion.gpkg")
        if os.path.exists(gp):
            ans = QMessageBox.question(self, fruit.name(),
                                       tr("va.overwrite"))
            if ans != QMessageBox.StandardButton.Yes:
                return
            for old in QgsProject.instance().mapLayers().values():
                if os.path.normpath(old.source().split("|")[0]) == \
                        os.path.normpath(gp):
                    QgsProject.instance().removeMapLayer(old.id())
        try:
            gp, info = candidates.sample(tif, folder, self.sp_cand.value(),
                                         self.sp_rest.value(),
                                         self.sp_seed.value())
        except Exception as e:
            QMessageBox.critical(self, fruit.name(), str(e))
            return
        lyr = QgsVectorLayer(gp + "|layername=muestra",
                             tr("va.layername"), "ogr")
        if lyr.isValid():
            idx = lyr.fields().indexOf("clase_real")
            es = lang() == "es"
            vmap = [{(lab_es if es else lab_en): val}
                    for val, lab_es, lab_en in candidates.LABELS]
            lyr.setEditorWidgetSetup(idx, QgsEditorWidgetSetup(
                "ValueMap", {"map": vmap}))
            QgsProject.instance().addMapLayer(lyr)
        self.fw_sample.setFilePath(gp)
        s = info["strata"]
        QMessageBox.information(self, fruit.name(), tr(
            "va.made", s["candidato"]["points"], s["resto"]["points"], gp))

    # ------------------------------------------------------------ accuracy
    def compute(self):
        folder = self.fw_folder.filePath().strip()
        gp = self.fw_sample.filePath().strip()
        if not gp or not os.path.exists(gp):
            go_to(self.sections, 1, self.fw_sample)
            QMessageBox.warning(self, fruit.name(), tr("va.nosample"))
            return
        # unsaved edits in QGIS are not in the file yet
        for lyr in QgsProject.instance().mapLayers().values():
            if (os.path.normpath(lyr.source().split("|")[0])
                    == os.path.normpath(gp) and lyr.isEditable()
                    and lyr.isModified()):
                QMessageBox.warning(self, fruit.name(), tr("va.unsaved"))
                return
        try:
            r = candidates.accuracy(gp, folder or os.path.dirname(
                os.path.dirname(gp)))
        except Exception as e:
            QMessageBox.critical(self, fruit.name(), str(e))
            return
        st = r["strata"]
        lines = [
            tr("va.r.used", st["candidato"]["n"], st["resto"]["n"],
               st["candidato"]["unused"] + st["resto"]["unused"]),
            "",
            tr("va.r.ua", _pct(r["user_acc"])),
            tr("va.r.pa", _pct(r["producer_acc"])),
            tr("va.r.oa", _pct(r["overall_acc"])),
            "",
            tr("va.r.mapped", num(r["mapped_ha"], 0)),
            tr("va.r.citrus", num(r["citrus_ha"], 0),
               num(r["citrus_ci95"], 0)),
            "",
            tr("va.r.what"),
        ]
        names = {v: (e if lang() == "es" else n)
                 for v, e, n in candidates.LABELS}
        for nm in ("candidato", "resto"):
            b = r["breakdown"].get(nm, {})
            parts = ", ".join("%s %d" % (names.get(k, k), b[k])
                              for k in sorted(b, key=lambda k: -b[k]))
            lines.append("  %s: %s" % (tr("va.st." + nm), parts or "–"))
        if min(st["candidato"]["n"], st["resto"]["n"]) < 30:
            lines += ["", tr("va.r.few")]
        lines += ["", tr("va.r.csv", r["csv"])]
        self.out.setPlainText("\n".join(lines))

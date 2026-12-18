"""Tab 2: evergreen trees (green in both seasons)."""

import os

from qgis.core import QgsApplication
from qgis.gui import QgsFileWidget
from qgis.PyQt.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox,
                                 QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                                 QMessageBox, QSpinBox, QVBoxLayout, QWidget)

from ..core import classify, composite, network
from ..core import fruit
from ..core.compat import qenum
from ..core.i18n import tr
from ..core.task import EvergreenTask
from .maplayers import add_rasters
from .translatable import Translatable
from .ui import RunBar, Sections, go_to, hint, req_label

MODES = ("otsu", "manual", "metrics")


def spin(lo, hi, val, step=0.01, dec=2, suffix=""):
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setDecimals(dec)
    s.setSingleStep(step)
    s.setValue(val)
    if suffix:
        s.setSuffix(suffix)
    return s


def mode_combo(dlg):
    cb = QComboBox()
    for m in MODES:
        cb.addItem(tr("mode." + m), m)
    cb.setCurrentIndex(MODES.index("manual"))
    return cb


def retr_mode_combo(cb):
    for i in range(cb.count()):
        cb.setItemText(i, tr("mode." + cb.itemData(i)))


class EvergreenTab(QWidget, Translatable):
    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.iface = iface
        self.task = None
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
        v = self.sections.page("ev.sec.data", "ev.sec.data.hint",
                               required=True)
        g = QGroupBox()
        f = QFormLayout(g)
        self.fw_in = QgsFileWidget()
        self.fw_in.setStorageMode(qenum(QgsFileWidget, "StorageMode",
                                        "GetDirectory"))
        self.cb_index = QComboBox()
        for ix in composite.GREEN_INDICES:
            self.cb_index.addItem(ix, ix)
        self.cb_index.currentIndexChanged.connect(self._index_changed)
        f.addRow(req_label(self, "ev.folder"), self.fw_in)
        f.addRow(req_label(self, "ev.index"), self.cb_index)
        v.addWidget(g)
        v.addWidget(hint(self, "ev.index.hint"))
        v.addStretch(1)

        # ---- 2 · rule and thresholds
        v = self.sections.page("ev.sec.rule", "ev.sec.rule.hint")
        g = QGroupBox()
        f = QFormLayout(g)
        self.cb_mode = mode_combo(self)
        self._t(self.cb_mode.setToolTip, "mode.tip")
        self.sp_green = spin(-1, 1, classify.GREEN_DEFAULT["OSAVI"])
        self._t(self.sp_green.setToolTip, "ev.green.tip")
        self.chk_ndmi = QCheckBox()
        self._t(self.chk_ndmi.setText, "ev.ndmi")
        self._t(self.chk_ndmi.setToolTip, "ev.ndmi.tip")
        self.chk_ndmi.setChecked(True)
        self.sp_ndmi = spin(-1, 1, classify.NDMI_DEFAULT)
        self.chk_bsi = QCheckBox()
        self._t(self.chk_bsi.setText, "ev.bsi")
        self._t(self.chk_bsi.setToolTip, "ev.bsi.tip")
        self.chk_bsi.setChecked(False)
        self.sp_bsi = spin(-1, 1, classify.BSI_DEFAULT)
        f.addRow(self._lbl("mode"), self.cb_mode)
        f.addRow(self._lbl("ev.green"), self.sp_green)
        hn = QHBoxLayout()
        hn.addWidget(self.chk_ndmi)
        hn.addWidget(self.sp_ndmi)
        f.addRow(hn)
        hb = QHBoxLayout()
        hb.addWidget(self.chk_bsi)
        hb.addWidget(self.sp_bsi)
        f.addRow(hb)
        self.sp_obs = QSpinBox()
        self.sp_obs.setRange(0, 20)
        self.sp_obs.setValue(classify.MIN_OBS_DEFAULT)
        self._t(self.sp_obs.setToolTip, "ev.obs.tip")
        f.addRow(self._lbl("ev.obs"), self.sp_obs)
        v.addWidget(g)
        v.addWidget(hint(self, "thr.note"))
        v.addStretch(1)

        # ---- 3 · conifers
        v = self.sections.page("ev.sec.con", "ev.sec.con.hint")
        self.g_con = QGroupBox()
        self.g_con.setCheckable(True)
        self.g_con.setChecked(True)
        self._t(self.g_con.setTitle, "ev.con.use")
        f = QFormLayout(self.g_con)
        self.sp_nir = spin(0, 1, classify.NIR_DEFAULT)
        self._t(self.sp_nir.setToolTip, "ev.nir.tip")
        self.chk_dem = QCheckBox()
        self._t(self.chk_dem.setText, "ev.dem")
        self._t(self.chk_dem.setToolTip, "ev.dem.tip")
        self.chk_dem.setChecked(True)
        self.sp_z = spin(-100, 6000, classify.ZMIN_DEFAULT, 50, 0, " m")
        self.chk_dem.toggled.connect(self.sp_z.setEnabled)
        self.chk_shade = QCheckBox()
        self._t(self.chk_shade.setText, "ev.shade")
        self._t(self.chk_shade.setToolTip, "ev.shade.tip")
        self.chk_shade.setChecked(True)
        f.addRow(self._lbl("ev.nir"), self.sp_nir)
        hz = QHBoxLayout()
        hz.addWidget(self.chk_dem)
        hz.addWidget(self.sp_z)
        f.addRow(hz)
        f.addRow(self.chk_shade)
        v.addWidget(self.g_con)
        v.addWidget(hint(self, "ev.con.note"))
        v.addStretch(1)
        self.cb_mode.currentIndexChanged.connect(self._mode_changed)
        self.chk_ndmi.toggled.connect(self._mode_changed)
        self.chk_bsi.toggled.connect(self._mode_changed)
        self._mode_changed()

        self.bar = RunBar(self, lay, "ev.run", self.run, self.cancel)

    def _index_changed(self, *_):
        ix = self.cb_index.currentData()
        self.sp_green.setValue(classify.GREEN_DEFAULT.get(ix, 0.3))

    def _mode_changed(self, *_):
        manual = self.cb_mode.currentData() == "manual"
        metrics = self.cb_mode.currentData() == "metrics"
        self.sp_green.setEnabled(manual)
        self.chk_ndmi.setEnabled(not metrics)
        self.chk_bsi.setEnabled(not metrics)
        self.sp_ndmi.setEnabled(manual and self.chk_ndmi.isChecked())
        # the soil mask uses its typed value in every mode
        self.sp_bsi.setEnabled(not metrics and self.chk_bsi.isChecked())
        if hasattr(self, "sp_nir"):
            self.sp_nir.setEnabled(manual)

    def _retranslate_extra(self):
        self.sections.retranslate()
        retr_mode_combo(self.cb_mode)

    def set_folder(self, folder):
        self.fw_in.setFilePath(folder)

    def config(self):
        return {"green_index": self.cb_index.currentData(),
                "mode": self.cb_mode.currentData(),
                "use_ndmi": self.chk_ndmi.isChecked(),
                "use_bsi": self.chk_bsi.isChecked(),
                "t_green": self.sp_green.value(),
                "t_ndmi": self.sp_ndmi.value(),
                "t_bsi": self.sp_bsi.value(),
                "min_obs": self.sp_obs.value(),
                "conifers": self.g_con.isChecked(),
                "t_nir": self.sp_nir.value(),
                "use_dem": self.chk_dem.isChecked(),
                "z_min": self.sp_z.value(),
                "shade_flag": self.chk_shade.isChecked()}

    def check(self, cfg, folder):
        """Missing input -> (section, widget, message) or None."""
        if not folder or not os.path.isdir(folder):
            return 0, self.fw_in, tr("err.nofolder")
        need = [(cfg["green_index"], 0, self.cb_index)]
        if cfg["use_ndmi"]:
            need.append(("NDMI", 1, self.chk_ndmi))
        if cfg["use_bsi"]:
            need.append(("BSI", 1, self.chk_bsi))
        if cfg["conifers"]:
            need.append(("NIR", 2, self.g_con))
        for ix, sec, w in need:
            wins = ("seca", "lluvias") if sec == 0 else ("seca",)
            for win in wins:
                if not os.path.exists(composite.comp_path(folder, ix, win)):
                    return sec, w, tr("pl.nocomp", ix, tr("win." + win))
        return None

    def run(self):
        folder = self.fw_in.filePath().strip()
        cfg = self.config()
        bad = self.check(cfg, folder)
        if bad:
            go_to(self.sections, bad[0], bad[1])
            QMessageBox.warning(self, fruit.name(), bad[2])
            return
        self.task = EvergreenTask(folder, cfg,
                                  network.gdal_options("earth-search"))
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
        for k, v in t.result["thresholds"].items():
            self.bar.msg(tr("thr.used", k, v))
        n = add_rasters(t.result["files"])
        self.bar.msg(tr("done.files", len(t.result["files"]), n))

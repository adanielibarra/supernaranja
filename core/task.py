"""Background tasks (QgsTask) so QGIS stays responsive."""

import os

from qgis.core import QgsTask, QgsMessageLog, Qgis
from qgis.PyQt.QtCore import pyqtSignal

from . import pipeline
from .compat import qenum

TAG = "SuperNaranja"


class _Base(QgsTask):
    message = pyqtSignal(str)

    def __init__(self, title):
        super().__init__(title, qenum(QgsTask, "Flag", "CanCancel"))
        self.result = None
        self.error = None

    def _log(self, msg):
        if self.isCanceled():
            raise pipeline.Cancelled()
        QgsMessageLog.logMessage(msg, TAG,
                                 qenum(Qgis, "MessageLevel", "Info"))
        self.message.emit(msg)

    def _safe(self, fn):
        try:
            self.result = fn()
            return True
        except pipeline.Cancelled:
            return False
        except Exception as e:  # shown in the tab's log
            import traceback
            QgsMessageLog.logMessage(traceback.format_exc(), TAG,
                                     qenum(Qgis, "MessageLevel", "Warning"))
            self.error = str(e)
            return False


class ImagesTask(_Base):
    def __init__(self, grid, folder, **kw):
        super().__init__("SuperNaranja: Sentinel-2")
        self.grid, self.folder, self.kw = grid, folder, kw

    def run(self):
        return self._safe(lambda: pipeline.run_images(
            self.grid, self.folder, log=self._log,
            cancel=self.isCanceled, progress=self.setProgress, **self.kw))


class EvergreenTask(_Base):
    def __init__(self, folder, cfg, gdal_opts=None):
        super().__init__("SuperNaranja: perennes")
        self.folder, self.cfg, self.gdal_opts = folder, cfg, gdal_opts

    def run(self):
        return self._safe(lambda: pipeline.run_evergreen(
            self.folder, self.cfg, gdal_opts=self.gdal_opts, log=self._log))


class ConnectionTask(_Base):
    def __init__(self, grid, d0, d1, collection_key, s2_opts, pc_key):
        super().__init__("SuperNaranja: prueba de conexión")
        self.args = (grid, d0, d1, collection_key)
        self.s2_opts, self.pc_key = s2_opts, pc_key

    def run(self):
        from . import conntest
        from .stac_client import qgis_get_json, qgis_post_json
        return self._safe(lambda: conntest.run(
            *self.args, post_json=qgis_post_json, get_json=qgis_get_json,
            s2_opts=self.s2_opts, pc_key=self.pc_key, log=self._log))


class CandidatesTask(_Base):
    """Step 4: candidate polygons and, optionally, areas per group."""

    def __init__(self, class_tif, zone_path, folder, values, min_ha,
                 group_path=None, group_field=None):
        super().__init__("SuperNaranja: candidatos")
        self.args = (class_tif, zone_path, folder, values, min_ha)
        self.group = (group_path, group_field)

    def run(self):
        from . import candidates

        def go():
            cls, zone, folder, values, min_ha = self.args
            r = candidates.candidates(cls, zone, folder, values, min_ha,
                                      log=self._log)
            gp, gf = self.group
            if gp and gf:
                rows, out = candidates.areas_by_group(r["raster"], gp, gf)
                r["groups"] = rows
                r["groups_out"] = out
                r["groups_csv"] = candidates.write_areas_csv(
                    rows, out, os.path.join(candidates.out_dir(folder),
                                            "superficie_por_grupo.csv"), gf)
            return r
        return self._safe(go)

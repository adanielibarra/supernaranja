"""Connection test: one small check per data source, so the user knows
which one fails before a long run.

  1. Sentinel-2: catalogue search (1 scene) + read a 64 x 64 window of SCL
  2. Planetary Computer: catalogue search (1 Sentinel-1 RTC scene); with a
     key, also the read token and a 64 x 64 window of VH
  3. WRI/Meta canopy height: open the tile of the area
  4. Copernicus DEM: open the tile of the area

Runs outside the main thread (QgsTask). Returns a list of (ok, message).
"""

import time

from osgeo import gdal

from . import chm, dem, s1, stac_client
from .i18n import tr
from .s2 import gdal_path, set_remote_options

gdal.UseExceptions()


def _read_small(path):
    ds = gdal.Open(path)
    b = ds.GetRasterBand(1)
    n = min(64, ds.RasterXSize, ds.RasterYSize)
    b.ReadRaster(0, 0, n, n)


def _hint(msg):
    m = str(msg)
    if any(k in m for k in ("403", "Access Denied", "InvalidAccessKeyId",
                            "SignatureDoesNotMatch", "401")):
        return tr("ct.hint.keys")
    if any(k in m.lower() for k in ("timed out", "resolve", "connect")):
        return tr("ct.hint.proxy")
    return ""


def run(grid, d0, d1, collection_key, post_json, get_json, s2_opts,
        pc_key="", log=None):
    log = log or (lambda m: None)
    out = []

    def add(ok, msg):
        out.append((ok, msg))
        log(("OK  " if ok else "ERROR  ") + msg)

    bbox = grid.bbox_4326()
    # 1. Sentinel-2
    t0 = time.time()
    try:
        sc = stac_client.search(bbox, d0, d1, collection_key=collection_key,
                                max_cloud=100, bands=["SCL"],
                                post_json=post_json, max_items=1)
        sc = [s for s in sc if "SCL" in s.assets]
        if not sc:
            add(False, tr("ct.s2.none"))
        else:
            set_remote_options(s2_opts)
            _read_small(gdal_path(sc[0].assets["SCL"].href))
            add(True, tr("ct.s2.ok", sc[0].label, time.time() - t0))
    except Exception as e:
        add(False, tr("ct.s2.fail", e) + _hint(e))
    # 2. Planetary Computer (Sentinel-1 RTC)
    t0 = time.time()
    try:
        items = s1.search(bbox, d0, d1, post_json, max_items=1)
        if not items:
            add(False, tr("ct.s1.none"))
        elif not pc_key:
            add(True, tr("ct.s1.nokey", len(items)))
        else:
            tok = s1.get_token(pc_key, get_json)
            set_remote_options(s2_opts, drop=(
                "CPL_VSIL_CURL_ALLOWED_EXTENSIONS", "AWS_NO_SIGN_REQUEST"))
            _read_small(gdal_path(s1.signed(
                items[0]["assets"][s1.ASSET]["href"], tok)))
            add(True, tr("ct.s1.ok", time.time() - t0))
    except Exception as e:
        add(False, tr("ct.s1.fail", e) + _hint(e))
    # 3 and 4. public files: open the first tile that exists
    for key, urls in (("ct.chm", chm.urls_for(grid)),
                      ("ct.dem", dem.urls_for(grid))):
        t0 = time.time()
        set_remote_options(s2_opts)
        err = None
        for u in urls:
            try:
                ds = gdal.Open("/vsicurl/" + u)
                if ds is not None:
                    add(True, tr(key + ".ok", u.rsplit("/", 1)[-1],
                                 time.time() - t0))
                    err = False
                    break
            except Exception as e:
                err = e
        if err is not False:
            add(False, tr(key + ".fail", err or "") + _hint(err or ""))
    return out

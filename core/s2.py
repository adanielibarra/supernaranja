"""Sentinel-2 L2A for one season window: search, and one file per
satellite pass on the common grid.

Per pass (all tiles of one datatake, mosaicked):
  1. SCL onto the grid (nearest). Clear fraction inside the AOI polygon
     (classes in CLEAR_SCL; pixels outside the swath count as not clear).
     Below the minimum the pass is skipped before reading anything else.
  2. B02, B04, B08, B8A, B11 onto the grid. 10 m bands with nearest (an
     exact copy when the tile is in the grid's UTM zone), 20 m bands with
     bilinear. Digital numbers are kept (UInt16, 0 = no data) with each
     band's scale and offset written in the VRT that stacks them.
Everything is warped straight to disk: memory does not grow with the area,
disk does (about 6 bands x 2 bytes x pixels, before compression).
"""

import math
import os

from osgeo import gdal

from . import stac_client
from .bands import CLEAR_SCL
from .i18n import tr

gdal.UseExceptions()

S2_BANDS = ["B02", "B04", "B08", "B8A", "B11", "SCL"]
NATIVE = {"B02": 10, "B04": 10, "B08": 10, "B8A": 20, "B11": 20,
          "SCL": 20}

GDAL_REMOTE_OPTIONS = {
    "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
    "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif,.TIF,.tiff,.jp2,.JP2",
    "GDAL_HTTP_MAX_RETRY": "4",
    "GDAL_HTTP_RETRY_DELAY": "3",
    "GDAL_HTTP_MULTIRANGE": "YES",
    "GDAL_HTTP_MERGE_CONSECUTIVE_RANGES": "YES",
    "VSI_CACHE": "TRUE",
    "AWS_NO_SIGN_REQUEST": "YES",
}


class PassSkipped(Exception):
    pass


def set_remote_options(extra=None, drop=()):
    opts = dict(GDAL_REMOTE_OPTIONS)
    opts.update(extra or {})
    for k in drop:
        opts.pop(k, None)
        gdal.SetThreadLocalConfigOption(k, None)
    for k, v in opts.items():
        gdal.SetThreadLocalConfigOption(k, v)


def gdal_path(href):
    if href.startswith("s3://"):
        return "/vsis3/" + href[5:]
    if href.startswith(("http://", "https://")):
        return "/vsicurl/" + href
    return href  # local path (tests)


def search_passes(grid, date_from, date_to, collection_key, max_cloud,
                  post_json):
    """Scenes of the window grouped by satellite pass, sorted by date.
    Returns a list of lists of stac_client.Scene."""
    scenes = stac_client.search(grid.bbox_4326(), date_from, date_to,
                                collection_key=collection_key,
                                max_cloud=max_cloud, bands=S2_BANDS,
                                post_json=post_json)
    groups = {}
    for sc in scenes:
        if sc.missing:
            continue
        groups.setdefault(sc.datatake, []).append(sc)
    return sorted(groups.values(), key=lambda g: g[0].datetime)


def _epsg_of(ds):
    from osgeo import osr
    s = osr.SpatialReference(wkt=ds.GetProjection())
    code = s.GetAuthorityCode(None)
    return int(code) if code else None


CREATE = ["COMPRESS=DEFLATE", "PREDICTOR=2", "TILED=YES",
          "BIGTIFF=IF_SAFER"]
WARP_MEM_MB = 128


def _warp_band(hrefs, grid, band, dst):
    """Mosaic the band of all tiles of a pass onto the grid, written
    straight to the GeoTIFF `dst` (GDAL warps it in chunks, so memory does
    not grow with the area). Returns the resampling used."""
    srcs = [gdal_path(h) for h in hrefs]
    ds = gdal.Open(srcs[0])
    same_zone = _epsg_of(ds) == grid.epsg
    ds = None
    if band == "SCL":
        alg = "near"
    elif NATIVE[band] == 10 and same_zone:
        alg = "near"
    else:
        alg = "bilinear"
    gdal.Warp(dst, srcs, format="GTiff", resampleAlg=alg,
              srcNodata=0, dstNodata=0, outputType=gdal.GDT_UInt16,
              multithread=False, creationOptions=CREATE,
              warpMemoryLimit=WARP_MEM_MB * 1024 * 1024,
              **grid.warp_kwargs())  # closed when the result drops
    return alg


def pass_tag(group):
    sc = group[0]
    return "%s_%s" % (sc.date.replace("-", ""), sc.platform.replace(
        "sentinel-", "S").upper() or sc.id.split("_")[0])


def download_pass(group, grid, mask, out_dir, window, min_clear=0.3,
                  gdal_opts=None, log=None):
    """One pass on the grid: a folder S2_<tag>/ with one GeoTIFF per band
    and S2_<tag>.vrt that stacks them (6 bands, DN with each band's scale
    and offset). `mask` is a blocks.Mask. Returns a manifest record.
    Raises PassSkipped when too cloudy."""
    import shutil

    import numpy as np

    from . import blocks
    log = log or (lambda m: None)
    set_remote_options(gdal_opts)
    tag = pass_tag(group)
    vrt = os.path.join(out_dir, "S2_%s.vrt" % tag)
    bdir = os.path.join(out_dir, "S2_%s" % tag)
    rec = {"window": window, "tag": tag, "date": group[0].date,
           "platform": group[0].platform,
           "tiles": " ".join(s.tile for s in group),
           "scene_ids": " ".join(s.id for s in group),
           "baseline": group[0].baseline,
           "cloud_tile_pct": round(min(s.cloud_tile for s in group), 1)}
    if os.path.exists(vrt):
        rec.update(status="ok", file=os.path.basename(vrt),
                   reason=tr("s2.reused"))
        return rec
    if any(math.isnan(s.assets[b].offset) for s in group
           for b in S2_BANDS if b != "SCL"):
        # unknown processing baseline: better skip than a wrong offset
        rec["status"] = "skipped_offset"
        raise PassSkipped(tr("s2.nooffset"), rec)
    os.makedirs(bdir, exist_ok=True)
    scl_path = os.path.join(bdir, "SCL.tif")
    _warp_band([s.assets["SCL"].href for s in group], grid, "SCL", scl_path)
    # clear fraction inside the AOI, strip by strip
    r = blocks.Reader(scl_path, raw=True)
    n_in = n_clear = 0
    for row0, n in blocks.blocks(grid):
        inside = mask.read(row0, n)
        n_in += int(inside.sum())
        n_clear += int((np.isin(r.read(row0, n), CLEAR_SCL) & inside).sum())
    r.close()
    frac = n_clear / n_in if n_in else 0.0
    rec["clear_aoi_pct"] = round(100 * frac, 1)
    log(tr("s2.clear", tag, 100 * frac))
    if frac < min_clear:
        shutil.rmtree(bdir, ignore_errors=True)
        rec["status"] = "skipped_cloudy"
        raise PassSkipped(tr("s2.cloudy", 100 * frac, 100 * min_clear), rec)
    algs = {}
    for b in S2_BANDS:
        if b != "SCL":
            log("  %s" % b)
            algs[b] = _warp_band([s.assets[b].href for s in group], grid, b,
                                 os.path.join(bdir, b + ".tif"))
    files = [os.path.join(bdir, b + ".tif") for b in S2_BANDS]
    tmp = vrt + ".part"
    ds = gdal.BuildVRT(tmp, files, separate=True)
    for i, b in enumerate(S2_BANDS, start=1):
        band = ds.GetRasterBand(i)
        band.SetDescription(b)
        band.SetNoDataValue(0)
        if b != "SCL":
            a = group[0].assets[b]
            band.SetScale(a.scale)
            band.SetOffset(a.offset)
    ds.SetMetadata({"window": window, "date": group[0].date,
                    "scene_ids": rec["scene_ids"],
                    "processing_baseline": group[0].baseline,
                    "platform": group[0].platform,
                    "resampling": ", ".join("%s %s" % kv
                                            for kv in sorted(algs.items())),
                    "reflectance": "DN * scale + offset (per band)"})
    ds.FlushCache()
    ds = None
    # the VRT points to the band files with paths relative to itself
    os.replace(tmp, vrt)
    rec.update(status="ok", file=os.path.basename(vrt))
    return rec

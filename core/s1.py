"""Sentinel-1 VH backscatter from the Planetary Computer RTC collection.

Collection sentinel-1-rtc (Microsoft Planetary Computer): GRD scenes with
radiometric terrain correction, gamma naught, 10 m, Cloud Optimized
GeoTIFF. Reading the pixels needs a SAS token, and for this collection the
token needs a Planetary Computer subscription key (header
Ocp-Apim-Subscription-Key).

Per scene the VH band is resampled onto the common grid (bilinear) and
kept in linear power. The composite is the per-pixel median of the linear
values, converted to dB at the end (10 log10). If a scene looks like it is
already in dB (median below zero), it is converted back to linear first.
"""

import os
import warnings

import numpy as np
from osgeo import gdal

from . import stac_client
from .grid import NODATA
from .i18n import tr
from .s2 import gdal_path, set_remote_options

gdal.UseExceptions()

PC_STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
PC_SAS_URL = "https://planetarycomputer.microsoft.com/api/sas/v1/token/%s"
PC_ACCOUNT_PAGE = "https://planetarycomputer.microsoft.com/"
COLLECTION = "sentinel-1-rtc"
ASSET = "vh"
S1_NODATA = -32768.0


class S1Error(Exception):
    pass


def search(bbox_4326, date_from, date_to, post_json, orbit=None,
           max_items=400):
    """RTC items of the window that carry a VH band. orbit: None,
    'ascending' or 'descending'."""
    payload = {
        "collections": [COLLECTION],
        "bbox": list(bbox_4326),
        "datetime": "%sT00:00:00Z/%sT23:59:59Z" % (date_from, date_to),
        "limit": 100,
    }
    if orbit:
        payload["query"] = {"sat:orbit_state": {"eq": orbit}}
    items = stac_client.paged_search(PC_STAC + "/search", payload, post_json,
                                     max_items)
    out = [it for it in items if ASSET in it.get("assets", {})]
    out.sort(key=lambda it: it.get("properties", {}).get("datetime", ""))
    return out


def get_token(key, get_json):
    """SAS token string for the collection."""
    if not key:
        raise S1Error(tr("s1.nokey"))
    try:
        js = get_json(PC_SAS_URL % COLLECTION,
                      {"Ocp-Apim-Subscription-Key": key.strip()})
    except Exception as e:
        raise S1Error(tr("s1.token.fail", e))
    tok = js.get("token") if isinstance(js, dict) else None
    if not tok:
        raise S1Error(tr("s1.token.fail", str(js)[:200]))
    return tok


def signed(href, token):
    return href + ("&" if "?" in href else "?") + token


def scene_tag(item):
    p = item.get("properties", {})
    return "%s_%s_%s" % (p.get("datetime", "")[:10].replace("-", ""),
                         (p.get("sat:orbit_state") or "x")[:3],
                         item["id"][:3])


def download_scene(item, token, grid, out_dir, gdal_opts=None):
    """VH (linear) of one scene on the grid, saved as S1_<tag>.tif.
    Warped straight to disk and checked strip by strip. Returns the path,
    or None if the scene does not touch the AOI."""
    from . import blocks
    # SAS URLs end in a query string: no extension filter here
    set_remote_options(gdal_opts, drop=("CPL_VSIL_CURL_ALLOWED_EXTENSIONS",
                                        "AWS_NO_SIGN_REQUEST"))
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "S1_%s.tif" % scene_tag(item))
    if os.path.exists(path):
        return path
    href = signed(item["assets"][ASSET]["href"], token)
    tmp = path + ".part.tif"
    gdal.Warp(tmp, gdal_path(href), format="GTiff", resampleAlg="bilinear",
              srcNodata=S1_NODATA, dstNodata=NODATA,
              outputType=gdal.GDT_Float32,
              creationOptions=["COMPRESS=DEFLATE", "PREDICTOR=3",
                               "TILED=YES", "BIGTIFF=IF_SAFER"],
              warpMemoryLimit=128 * 1024 * 1024, **grid.warp_kwargs())
    # pass 1: any data, and linear or dB (median of a sample)
    r = blocks.Reader(tmp)
    smp = blocks.Sampler(grid.width * grid.height, 50_000)
    for row0, n in blocks.blocks(grid):
        a = r.read(row0, n)
        a[a == S1_NODATA] = np.nan
        smp.add(a)
    r.close()
    v = smp.values()
    if v.size == 0:
        os.remove(tmp)
        return None
    in_db = float(np.median(v)) < 0
    # pass 2: to linear, invalid -> no data
    ds = gdal.Open(tmp, gdal.GA_Update)
    b = ds.GetRasterBand(1)
    for row0, n in blocks.blocks(grid):
        a = b.ReadAsArray(0, row0, grid.width, n).astype(np.float32)
        bad = (a == NODATA) | (a == S1_NODATA) | ~np.isfinite(a)
        if in_db:
            with np.errstate(over="ignore", invalid="ignore"):
                a = np.power(10.0, a / 10.0)
        a[bad | (a <= 0) | ~np.isfinite(a)] = NODATA
        b.WriteArray(a, 0, row0)
    b.SetDescription("VH gamma0 linear")
    ds.SetMetadata({"item": item["id"], "collection": COLLECTION,
                    "datetime": item.get("properties", {}).get(
                        "datetime", ""),
                    "orbit_state": item.get("properties", {}).get(
                        "sat:orbit_state", ""),
                    "converted_from_db": str(in_db)})
    ds.FlushCache()
    b = ds = None
    os.replace(tmp, path)
    return path


def vh_path(folder, window):
    return os.path.join(folder, "compuestos", "VH_dB_%s.tif" % window)


def composite(grid, folder, window, files, cancel=None):
    """Median of linear VH over the scenes, written in dB."""
    cancel = cancel or (lambda: False)
    from . import blocks
    if not files:
        raise S1Error(tr("s1.noscenes"))
    mask = blocks.Mask(grid, folder)
    dss = [gdal.Open(f) for f in files]
    out = grid.create(vh_path(folder, window))
    nobs_ds = grid.create(os.path.join(folder, "compuestos",
                                       "n_obs_VH_%s.tif" % window), 1,
                          gdal.GDT_Int16, -1)
    h, w = grid.height, grid.width
    step = blocks.rows_per_block(w, max(1, len(dss) // 8))
    for row0 in range(0, h, step):
        if cancel():
            raise RuntimeError("cancelled")
        n = min(step, h - row0)
        st = np.full((len(dss), n, w), np.nan, np.float32)
        for k, ds in enumerate(dss):
            a = ds.GetRasterBand(1).ReadAsArray(0, row0, w, n)
            a = a.astype(np.float32)
            a[a == NODATA] = np.nan
            st[k] = a
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            med = np.nanmedian(st, axis=0)
            db = 10.0 * np.log10(med)
        inside = mask.read(row0, n)
        db[~np.isfinite(db) | ~inside] = NODATA
        out.GetRasterBand(1).WriteArray(db.astype(np.float32), 0, row0)
        nobs = np.isfinite(st).sum(axis=0).astype(np.int16)
        nobs[~inside] = -1
        nobs_ds.GetRasterBand(1).WriteArray(nobs, 0, row0)
    out.GetRasterBand(1).SetDescription("VH dB %s" % window)
    out.SetMetadata({"composite": "median of linear gamma0, then 10 log10",
                     "scenes": str(len(files)), "window": window})
    out = nobs_ds = dss = None
    blocks.build_overviews(vh_path(folder, window))
    return vh_path(folder, window)

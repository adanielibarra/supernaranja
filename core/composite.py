"""Indices per pass and median composite per season window.

For each pass of a window the indices are computed per pixel on the clear
pixels (SCL classes in valid_scl, 4 vegetation and 5 not vegetated by
default) and the composite is the per-pixel median over the passes. The
number of clear observations per pixel is written too: a median of one or
two dates is weak and should be read with care.

Formulas (r = reflectance, DN * scale + offset):
  NDVI   = (N - R) / (N + R)
  SAVI   = 1.5 (N - R) / (N + R + 0.5)
  OSAVI  = (N - R) / (N + R + 0.16)
  MSAVI2 = (2N + 1 - sqrt((2N + 1)^2 - 8 (N - R))) / 2
  EVI2   = 2.5 (N - R) / (N + 2.4 R + 1)
  EVI    = 2.5 (N - R) / (N + 6 R - 7.5 B + 1)
  NDMI   = (N8A - SWIR1) / (N8A + SWIR1)
  BSI    = ((SWIR1 + R) - (N + B)) / ((SWIR1 + R) + (N + B))
  NIR    = N (B08 reflectance, for the conifer rule)
with B = B02, R = B04, N = B08, N8A = B8A, SWIR1 = B11. B8A and B11 are
20 m bands brought to the 10 m grid with bilinear resampling.
"""

import csv
import os
import warnings
from collections import OrderedDict

import numpy as np
from osgeo import gdal

from .grid import NODATA
from .i18n import tr

gdal.UseExceptions()

VALID_SCL_DEFAULT = (4, 5)
BLOCK_ROWS = 256


def _ratio(a, b):
    with np.errstate(divide="ignore", invalid="ignore"):
        out = a / b
    out[~np.isfinite(out)] = np.nan
    return out


def ndvi(r):
    return _ratio(r["B08"] - r["B04"], r["B08"] + r["B04"])


def savi(r):
    return 1.5 * _ratio(r["B08"] - r["B04"], r["B08"] + r["B04"] + 0.5)


def osavi(r):
    return _ratio(r["B08"] - r["B04"], r["B08"] + r["B04"] + 0.16)


def msavi2(r):
    n, red = r["B08"], r["B04"]
    with np.errstate(invalid="ignore"):
        disc = (2 * n + 1) ** 2 - 8 * (n - red)
        out = (2 * n + 1 - np.sqrt(disc)) / 2
    out[~np.isfinite(out)] = np.nan
    return out


def evi2(r):
    return 2.5 * _ratio(r["B08"] - r["B04"], r["B08"] + 2.4 * r["B04"] + 1)


def evi(r):
    den = r["B08"] + 6 * r["B04"] - 7.5 * r["B02"] + 1
    out = 2.5 * _ratio(r["B08"] - r["B04"], den)
    # EVI blows up when the blue band is off (haze, bright soil)
    out[(den < 0.1) | (np.abs(out) > 2)] = np.nan
    return out


def ndmi(r):
    return _ratio(r["B8A"] - r["B11"], r["B8A"] + r["B11"])


def nir(r):
    """B08 reflectance itself (conifers are darker in the NIR)."""
    out = r["B08"].copy()
    out[~np.isfinite(out)] = np.nan
    return out


def bsi(r):
    a = r["B11"] + r["B04"]
    b = r["B08"] + r["B02"]
    return _ratio(a - b, a + b)


# name: (function, bands, one-line description i18n key)
INDICES = OrderedDict([
    ("OSAVI", (osavi, ("B04", "B08"), "ix.osavi")),
    ("MSAVI2", (msavi2, ("B04", "B08"), "ix.msavi2")),
    ("EVI2", (evi2, ("B04", "B08"), "ix.evi2")),
    ("EVI", (evi, ("B02", "B04", "B08"), "ix.evi")),
    ("SAVI", (savi, ("B04", "B08"), "ix.savi")),
    ("NDVI", (ndvi, ("B04", "B08"), "ix.ndvi")),
    ("NDMI", (ndmi, ("B8A", "B11"), "ix.ndmi")),
    ("BSI", (bsi, ("B02", "B04", "B08", "B11"), "ix.bsi")),
    ("NIR", (nir, ("B08",), "ix.nir")),
])
DEFAULT_INDICES = ["OSAVI", "MSAVI2", "EVI2", "NDMI", "BSI", "NIR"]
GREEN_INDICES = ["OSAVI", "MSAVI2", "EVI2", "EVI", "SAVI", "NDVI"]


def comp_path(folder, index, window):
    return os.path.join(folder, "compuestos", "%s_%s.tif" % (index, window))


def nobs_path(folder, window):
    return os.path.join(folder, "compuestos", "n_obs_%s.tif" % window)


def _read_pass(ds, row0, nrows, valid_scl):
    """Reflectance dict for a block of one pass, NaN where not clear."""
    width = ds.RasterXSize
    names = [ds.GetRasterBand(i).GetDescription()
             for i in range(1, ds.RasterCount + 1)]
    scl = ds.GetRasterBand(names.index("SCL") + 1).ReadAsArray(
        0, row0, width, nrows)
    ok = np.isin(scl, valid_scl)
    out = {}
    for i, b in enumerate(names, start=1):
        if b == "SCL":
            continue
        band = ds.GetRasterBand(i)
        dn = band.ReadAsArray(0, row0, width, nrows).astype(np.float32)
        refl = dn * float(band.GetScale() or 1.0) + float(
            band.GetOffset() or 0.0)
        refl[(dn == 0) | ~ok] = np.nan
        out[b] = refl
    return out


def make_composites(grid, folder, window, files, indices,
                    valid_scl=VALID_SCL_DEFAULT, log=None, cancel=None):
    """Median composite of each index over the passes in `files`.
    Writes compuestos/<INDEX>_<window>.tif and n_obs_<window>.tif.
    Returns {index: path}."""
    log = log or (lambda m: None)
    cancel = cancel or (lambda: False)
    from . import blocks
    if not files:
        raise ValueError(tr("cp.nofiles", window))
    mask = blocks.Mask(grid, folder)
    dss = [gdal.Open(f) for f in files]
    outs = {ix: grid.create(comp_path(folder, ix, window)) for ix in indices}
    nds = grid.create(nobs_path(folder, window), 1, gdal.GDT_Int16, -1)
    h, w = grid.height, grid.width
    # the stacks hold passes x indices strips: keep them near
    # blocks.PIX_PER_BLOCK x 8 floats in total
    step = blocks.rows_per_block(w, max(1, len(dss) * len(indices) // 8))
    for row0 in range(0, h, step):
        if cancel():
            raise RuntimeError("cancelled")
        nrows = min(step, h - row0)
        stacks = {ix: np.full((len(dss), nrows, w), np.nan, np.float32)
                  for ix in indices}
        for k, ds in enumerate(dss):
            r = _read_pass(ds, row0, nrows, valid_scl)
            for ix in indices:
                stacks[ix][k] = INDICES[ix][0](r)
        inside = mask.read(row0, nrows)
        nobs = None
        for ix in indices:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                med = np.nanmedian(stacks[ix], axis=0)
            if nobs is None:
                nobs = np.isfinite(stacks[ix]).sum(axis=0).astype(np.int16)
            med[~np.isfinite(med) | ~inside] = NODATA
            outs[ix].GetRasterBand(1).WriteArray(med.astype(np.float32),
                                                 0, row0)
        nobs[~inside] = -1
        nds.GetRasterBand(1).WriteArray(nobs, 0, row0)
        log(tr("cp.block", window, min(100, 100 * (row0 + nrows) // h)))
    for ix, ds in outs.items():
        ds.GetRasterBand(1).SetDescription("%s %s" % (ix, window))
        ds.SetMetadata({"index": ix, "window": window,
                        "passes": str(len(files)),
                        "composite": "per-pixel median of clear passes",
                        "valid_scl": ",".join(map(str, valid_scl))})
        ds.FlushCache()
    nds.FlushCache()
    outs = nds = dss = None
    for ix in indices:
        blocks.build_overviews(comp_path(folder, ix, window))
    return {ix: comp_path(folder, ix, window) for ix in indices}


def read(path):
    """Array with NaN for no data."""
    ds = gdal.Open(path)
    b = ds.GetRasterBand(1)
    a = b.ReadAsArray().astype(np.float32)
    nd = b.GetNoDataValue()
    if nd is not None:
        a[a == nd] = np.nan
    return a


MANIFEST = "escenas.csv"
MANIFEST_FIELDS = ["window", "tag", "date", "platform", "tiles", "baseline",
                   "cloud_tile_pct", "clear_aoi_pct", "status", "reason",
                   "file", "scene_ids"]


def write_manifest(folder, records):
    path = os.path.join(folder, MANIFEST)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=MANIFEST_FIELDS,
                           extrasaction="ignore")
        w.writeheader()
        for r in records:
            w.writerow(r)
    return path


def files_of_window(folder, window):
    """Passes saved for a window, read from escenas.csv."""
    path = os.path.join(folder, MANIFEST)
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("window") == window and r.get("status") == "ok":
                p = os.path.join(folder, "s2", r["file"])  # .vrt
                if os.path.exists(p):
                    out.append(p)
    return out

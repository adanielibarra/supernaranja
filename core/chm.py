"""Canopy height from the WRI/Meta global map, version 1 (Tolan et al.).

The map is a set of Cloud Optimized GeoTIFFs in a public AWS bucket (no
account), one per Web Mercator quadkey of zoom 9:
  https://dataforgood-fb-data.s3.amazonaws.com/forests/v1/
      alsgedi_global_v6_float/chm/<quadkey>.tif
Pixel size about 1 m, height in metres. It is a single snapshot built
from imagery of several years (mostly 2018-2020), not the date of the
Sentinel windows.

On the 10 m grid each pixel gets the mean height of the 1 m pixels
(GDAL 'average', which may use the file's overviews). A 10 m pixel with
one tree and bare soil around it gets a low mean: the map sees closed
canopy better than scattered trees.
"""

import math
import os

import numpy as np
from osgeo import gdal

from . import blocks
from .grid import NODATA
from .s2 import set_remote_options

gdal.UseExceptions()

BASE = ("https://dataforgood-fb-data.s3.amazonaws.com/forests/v1/"
        "alsgedi_global_v6_float/chm/%s.tif")
ZOOM = 9
MAX_VALID_M = 120.0


def _tile_xy(lon, lat, z):
    lat = max(min(lat, 85.05112878), -85.05112878)
    n = 2 ** z
    x = int((lon + 180.0) / 360.0 * n)
    r = math.radians(lat)
    y = int((1.0 - math.asinh(math.tan(r)) / math.pi) / 2.0 * n)
    return min(max(x, 0), n - 1), min(max(y, 0), n - 1)


def quadkey(x, y, z):
    digits = []
    for i in range(z, 0, -1):
        d = 0
        mask = 1 << (i - 1)
        if x & mask:
            d += 1
        if y & mask:
            d += 2
        digits.append(str(d))
    return "".join(digits)


def quadkeys_for_bbox(bbox_4326, z=ZOOM):
    minx, miny, maxx, maxy = bbox_4326
    x0, y1 = _tile_xy(minx, miny, z)
    x1, y0 = _tile_xy(maxx, maxy, z)
    return [quadkey(x, y, z) for y in range(y0, y1 + 1)
            for x in range(x0, x1 + 1)]


def urls_for(grid):
    return [BASE % qk for qk in quadkeys_for_bbox(grid.bbox_4326())]


def height_path(folder):
    return os.path.join(folder, "compuestos", "altura_dosel_m.tif")


def fetch(grid, folder, gdal_opts=None, log=None):
    """Mean canopy height on the grid. Returns (path, tiles used)."""
    log = log or (lambda m: None)
    set_remote_options(gdal_opts)
    srcs = []
    for u in urls_for(grid):
        try:
            ds = gdal.Open("/vsicurl/" + u)
            if ds is not None:
                srcs.append("/vsicurl/" + u)
            ds = None
        except RuntimeError:
            log("  - " + u.rsplit("/", 1)[-1])
    if not srcs:
        raise RuntimeError("no canopy-height tile found for the area")
    ds0 = gdal.Open(srcs[0])
    nd = ds0.GetRasterBand(1).GetNoDataValue()
    ds0 = None
    path = height_path(folder)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".part.tif"
    kw = {}
    if nd is not None:
        kw["srcNodata"] = nd
    gdal.Warp(tmp, srcs, format="GTiff", resampleAlg="average",
              dstNodata=NODATA, outputType=gdal.GDT_Float32,
              creationOptions=["COMPRESS=DEFLATE", "PREDICTOR=3",
                               "TILED=YES", "BIGTIFF=IF_SAFER"],
              warpMemoryLimit=128 * 1024 * 1024, **kw, **grid.warp_kwargs())
    # out-of-range values and pixels outside the AOI -> no data
    mask = blocks.Mask(grid, folder)
    ds = gdal.Open(tmp, gdal.GA_Update)
    b = ds.GetRasterBand(1)
    for row0, n in blocks.blocks(grid):
        a = b.ReadAsArray(0, row0, grid.width, n).astype(np.float32)
        a[(a == NODATA) | (a < 0) | (a > MAX_VALID_M)
          | ~mask.read(row0, n)] = NODATA
        b.WriteArray(a, 0, row0)
    b.SetDescription("canopy height (m), mean of 1 m pixels")
    ds.SetMetadata({"source": "WRI/Meta High Resolution Canopy Height Maps "
                              "v1 (2024)",
                    "tiles": " ".join(x.rsplit("/", 1)[-1] for x in srcs)})
    ds.FlushCache()
    b = ds = None
    os.replace(tmp, path)
    blocks.build_overviews(path)
    return path, len(srcs)

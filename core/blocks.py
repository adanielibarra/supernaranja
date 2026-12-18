"""Block-by-block processing, so the memory used does not grow with the
size of the area (a whole state is hundreds of millions of 10 m pixels).

Every raster on the common grid is read and written in strips of whole
rows. The strip height is chosen so a strip has about PIX_PER_BLOCK
pixels, whatever the width of the grid.
"""

import os

import numpy as np
from osgeo import gdal, ogr

from .grid import NODATA

gdal.UseExceptions()

PIX_PER_BLOCK = 2_000_000
MASK_FILE = "zona_mascara.tif"
OVERVIEW_MIN_PIX = 4_000_000


def rows_per_block(width, layers=1):
    return max(8, int(PIX_PER_BLOCK // max(1, width * max(1, layers))))


def blocks(grid, layers=1):
    """(row0, nrows) strips covering the grid."""
    step = rows_per_block(grid.width, layers)
    for r in range(0, grid.height, step):
        yield r, min(step, grid.height - r)


# ------------------------------------------------------------ reading
class Reader:
    """Read strips of one band as float32 with NaN for no data (or the
    raw values with raw=True). Keeps the file open."""

    def __init__(self, path, band=1, raw=False):
        self.path = path
        self.ds = gdal.Open(path)
        self.band = self.ds.GetRasterBand(band)
        self.nodata = self.band.GetNoDataValue()
        self.raw = raw
        self.width = self.ds.RasterXSize
        self.height = self.ds.RasterYSize

    def read(self, row0, n):
        a = self.band.ReadAsArray(0, row0, self.width, n)
        if self.raw:
            return a
        a = a.astype(np.float32)
        if self.nodata is not None:
            a[a == self.nodata] = np.nan
        return a

    def read_padded(self, row0, n, pad=1):
        """Strip with `pad` extra rows above and below (edge rows
        repeated), for neighbourhood operations such as slope."""
        a0 = max(0, row0 - pad)
        a1 = min(self.height, row0 + n + pad)
        a = self.read(a0, a1 - a0)
        top = pad - (row0 - a0)
        bot = pad - (a1 - (row0 + n))
        if top:
            a = np.vstack([np.repeat(a[:1], top, 0), a])
        if bot:
            a = np.vstack([a, np.repeat(a[-1:], bot, 0)])
        return a

    def close(self):
        self.band = self.ds = None


def open_readers(paths, **kw):
    return {k: (Reader(p, **kw) if p else None) for k, p in paths.items()}


# ------------------------------------------------------------ writing
class Writer:
    """Write strips to a GeoTIFF on the grid."""

    def __init__(self, grid, path, dtype=gdal.GDT_Float32, nodata=NODATA,
                 description=""):
        self.path = path
        self.nodata = nodata
        self.ds = grid.create(path, 1, dtype, nodata)
        self.band = self.ds.GetRasterBand(1)
        if description:
            self.band.SetDescription(description)
        self.float = dtype in (gdal.GDT_Float32, gdal.GDT_Float64)

    def write(self, row0, a):
        if self.float:
            a = a.astype(np.float32, copy=True)
            a[~np.isfinite(a)] = self.nodata
        self.band.WriteArray(a, 0, row0)

    def close(self, metadata=None, overviews=None):
        if metadata:
            self.ds.SetMetadata({k: str(v) for k, v in metadata.items()})
        self.ds.FlushCache()
        self.band = self.ds = None
        if overviews:
            build_overviews(self.path, overviews)
        return self.path


def build_overviews(path, resampling="AVERAGE"):
    """Pyramids so QGIS draws big rasters quickly (skipped for small
    ones)."""
    ds = gdal.Open(path, gdal.GA_Update)
    w, h = ds.RasterXSize, ds.RasterYSize
    if w * h >= OVERVIEW_MIN_PIX:
        levels, f = [], 2
        while max(w, h) // f >= 256:
            levels.append(f)
            f *= 2
        if levels:
            gdal.SetConfigOption("COMPRESS_OVERVIEW", "DEFLATE")
            ds.BuildOverviews(resampling, levels)
    ds = None


# ------------------------------------------------------------ AOI mask
def mask_path(folder):
    return os.path.join(folder, MASK_FILE)


def write_mask(grid, folder):
    """AOI polygon burnt on the grid (1 inside, 0 outside), on disk."""
    path = mask_path(folder)
    if os.path.exists(path):
        return path
    ds = grid.create(path + ".part", 1, gdal.GDT_Byte, None)
    src = ogr.GetDriverByName("Memory").CreateDataSource("aoi")
    lyr = src.CreateLayer("aoi", grid.srs, ogr.wkbUnknown)
    f = ogr.Feature(lyr.GetLayerDefn())
    f.SetGeometry(grid.aoi_geom())
    lyr.CreateFeature(f)
    gdal.RasterizeLayer(ds, [1], lyr, burn_values=[1],
                        options=["ALL_TOUCHED=TRUE"])
    ds.FlushCache()
    ds = None
    os.replace(path + ".part", path)
    return path


class Mask:
    def __init__(self, grid, folder):
        self.r = Reader(write_mask(grid, folder), raw=True)

    def read(self, row0, n):
        return self.r.read(row0, n).astype(bool)

    def count(self, grid):
        return sum(int(self.read(r, n).sum()) for r, n in blocks(grid))


# ------------------------------------------------------------ sampling
class Sampler:
    """Random sample of up to `n` values gathered strip by strip (each
    finite value kept with the same probability), for Otsu and the
    histograms."""

    def __init__(self, total_pixels, n=300_000, seed=0):
        self.p = min(1.0, n / max(1, total_pixels))
        self.rng = np.random.default_rng(seed)
        self.parts = []

    def add(self, a, where=None):
        v = a if where is None else a[where]
        v = v[np.isfinite(v)]
        if v.size and self.p < 1.0:
            v = v[self.rng.random(v.size) < self.p]
        if v.size:
            self.parts.append(v.astype(np.float32))

    def values(self):
        return (np.concatenate(self.parts) if self.parts
                else np.zeros(0, np.float32))


class Counter:
    """Pixel count per class value, strip by strip."""

    def __init__(self):
        self.c = np.zeros(256, np.int64)

    def add(self, cls):
        self.c += np.bincount(cls.ravel(), minlength=256)[:256]

    def ha(self, value, pixel_ha=0.01):
        return float(self.c[int(value)]) * pixel_ha

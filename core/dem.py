"""Elevation from the Copernicus DEM GLO-30 (public AWS bucket, no
account), and a terrain-shade flag for the conifer rule.

Tiles of 1 x 1 degree, Cloud Optimized GeoTIFF:
  https://copernicus-dem-30m.s3.amazonaws.com/
      Copernicus_DSM_COG_10_<N|S>yy_00_<E|W>xxx_00_DEM/<same>.tif
The DEM is a surface model: over forest it is a few metres above the
ground. For an altitude threshold that does not matter.

Shade: with the slope and aspect of the DEM (on the 10 m grid) and the
sun at about 10:30 local solar time on the middle date of the dry
window (Sentinel-2 passes in the morning), the relative illumination
cos(i) / cos(zenith) is computed. Below SHADE_RI the pixel is in shade:
a dark slope there can look like a conifer only because of the shadow.
"""

import math
import os

import numpy as np
from osgeo import gdal

from .grid import NODATA, RES
from .s2 import set_remote_options

gdal.UseExceptions()

BASE = ("https://copernicus-dem-30m.s3.amazonaws.com/"
        "Copernicus_DSM_COG_10_%(n)s_00_%(e)s_00_DEM/"
        "Copernicus_DSM_COG_10_%(n)s_00_%(e)s_00_DEM.tif")
SHADE_RI = 0.75
SOLAR_HOUR = 10.5


def tile_name(lat_floor, lon_floor):
    n = ("N%02d" if lat_floor >= 0 else "S%02d") % abs(lat_floor)
    e = ("E%03d" if lon_floor >= 0 else "W%03d") % abs(lon_floor)
    return {"n": n, "e": e}


def urls_for(grid):
    minx, miny, maxx, maxy = grid.bbox_4326()
    out = []
    for lat in range(int(math.floor(miny)), int(math.floor(maxy)) + 1):
        for lon in range(int(math.floor(minx)), int(math.floor(maxx)) + 1):
            out.append(BASE % tile_name(lat, lon))
    return out


def dem_path(folder):
    return os.path.join(folder, "compuestos", "dem_m.tif")


def fetch(grid, folder, gdal_opts=None, log=None):
    """Elevation on the grid (bilinear). Cached in compuestos/dem_m.tif.
    Returns the path."""
    log = log or (lambda m: None)
    path = dem_path(folder)
    if os.path.exists(path):
        return path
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
        raise RuntimeError("no Copernicus DEM tile found for the area")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".part.tif"
    gdal.Warp(tmp, srcs, format="GTiff", resampleAlg="bilinear",
              dstNodata=NODATA, outputType=gdal.GDT_Float32,
              creationOptions=["COMPRESS=DEFLATE", "PREDICTOR=3",
                               "TILED=YES", "BIGTIFF=IF_SAFER"],
              warpMemoryLimit=128 * 1024 * 1024, **grid.warp_kwargs())
    ds = gdal.Open(tmp, gdal.GA_Update)
    ds.GetRasterBand(1).SetDescription(
        "elevation (m), Copernicus DEM GLO-30")
    ds.SetMetadata({"source": "Copernicus DEM GLO-30 (AWS open data)",
                    "tiles": " ".join(x.rsplit("/", 1)[-1] for x in srcs)})
    ds = None
    os.replace(tmp, path)
    from .blocks import build_overviews
    build_overviews(path)
    return path


def slope_aspect(z):
    """Slope and aspect (degrees; aspect clockwise from north, the
    direction the slope faces) of an elevation array on the 10 m grid."""
    zz = np.where(np.isfinite(z), z, np.nanmean(z) if np.isfinite(z).any()
                  else 0.0)
    gy_rows, gx = np.gradient(zz, RES)   # rows go south
    slope = np.degrees(np.arctan(np.hypot(gx, gy_rows)))
    aspect = (np.degrees(np.arctan2(-gx, gy_rows)) + 360.0) % 360.0
    slope[~np.isfinite(z)] = np.nan
    aspect[~np.isfinite(z)] = np.nan
    return slope, aspect


def sun_position(lat_deg, day_of_year, solar_hour=SOLAR_HOUR):
    """(zenith, azimuth) in degrees, azimuth clockwise from north."""
    decl = math.radians(23.44) * math.sin(
        math.radians(360.0 / 365.0 * (284 + day_of_year)))
    lat = math.radians(lat_deg)
    h = math.radians((solar_hour - 12.0) * 15.0)
    sin_alt = (math.sin(lat) * math.sin(decl)
               + math.cos(lat) * math.cos(decl) * math.cos(h))
    alt = math.asin(max(-1.0, min(1.0, sin_alt)))
    az = math.atan2(-math.sin(h),
                    math.tan(decl) * math.cos(lat)
                    - math.sin(lat) * math.cos(h))
    return 90.0 - math.degrees(alt), (math.degrees(az) + 360.0) % 360.0


def relative_illumination(z, lat_deg, day_of_year):
    slope, aspect = slope_aspect(z)
    zen, az = sun_position(lat_deg, day_of_year)
    zr, sr = math.radians(zen), np.radians(slope)
    cos_i = (math.cos(zr) * np.cos(sr)
             + math.sin(zr) * np.sin(sr) * np.cos(np.radians(az - aspect)))
    return cos_i / max(math.cos(zr), 1e-3), (zen, az)

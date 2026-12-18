"""Common 10 m grid for everything SuperNaranja writes (from CLAUDIA).

The grid is in the UTM zone of the centre of the area of interest, with
its corners on multiples of 20 m (absolute coordinates). Sentinel-2 tiles
of that zone sit on the same 10/20 m lattice, so their 10 m bands are copied
pixel by pixel (nearest, no shift). Tiles of a neighbouring zone, the 20 m
bands, Sentinel-1 and the canopy height map are resampled onto it.
"""

import json
import math
import os

from osgeo import gdal, ogr, osr

gdal.UseExceptions()

RES = 10.0
SNAP = 20.0
NODATA = -9999.0
GRID_FILE = "malla.json"


def srs_4326():
    s = osr.SpatialReference()
    s.ImportFromEPSG(4326)
    s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    return s


def utm_epsg(lon, lat):
    zone = int(math.floor((lon + 180.0) / 6.0)) + 1
    zone = min(max(zone, 1), 60)
    return (32600 if lat >= 0 else 32700) + zone


class Grid:
    def __init__(self, epsg, minx, maxy, width, height, aoi_wkt_4326):
        self.epsg = int(epsg)
        self.minx = float(minx)
        self.maxy = float(maxy)
        self.width = int(width)
        self.height = int(height)
        self.aoi_wkt_4326 = aoi_wkt_4326

    # ---- construction
    @classmethod
    def from_aoi(cls, aoi_wkt_4326, buffer_m=0.0):
        geom = ogr.CreateGeometryFromWkt(aoi_wkt_4326)
        if geom is None or geom.IsEmpty():
            raise ValueError("empty area of interest")
        c = geom.Centroid()
        epsg = utm_epsg(c.GetX(), c.GetY())
        g = geom.Clone()
        g.Segmentize(0.001)
        g.Transform(osr.CoordinateTransformation(srs_4326(),
                                                 cls._srs(epsg)))
        minx, maxx, miny, maxy = g.GetEnvelope()
        minx = math.floor((minx - buffer_m) / SNAP) * SNAP
        miny = math.floor((miny - buffer_m) / SNAP) * SNAP
        maxx = math.ceil((maxx + buffer_m) / SNAP) * SNAP
        maxy = math.ceil((maxy + buffer_m) / SNAP) * SNAP
        w = int(round((maxx - minx) / RES))
        h = int(round((maxy - miny) / RES))
        return cls(epsg, minx, maxy, w, h, aoi_wkt_4326)

    @staticmethod
    def _srs(epsg):
        s = osr.SpatialReference()
        s.ImportFromEPSG(int(epsg))
        s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
        return s

    # ---- properties
    @property
    def srs(self):
        return self._srs(self.epsg)

    @property
    def wkt(self):
        return self.srs.ExportToWkt()

    @property
    def geotransform(self):
        return (self.minx, RES, 0.0, self.maxy, 0.0, -RES)

    @property
    def bounds(self):
        """(minx, miny, maxx, maxy) in the grid CRS."""
        return (self.minx, self.maxy - self.height * RES,
                self.minx + self.width * RES, self.maxy)

    @property
    def area_km2(self):
        return self.width * self.height * RES * RES / 1e6

    def bbox_4326(self):
        """(minx, miny, maxx, maxy) lon/lat of the AOI itself."""
        g = ogr.CreateGeometryFromWkt(self.aoi_wkt_4326)
        minx, maxx, miny, maxy = g.GetEnvelope()
        return (minx, miny, maxx, maxy)

    def aoi_geom(self):
        """AOI polygon in the grid CRS."""
        g = ogr.CreateGeometryFromWkt(self.aoi_wkt_4326)
        g.Segmentize(0.001)
        g.Transform(osr.CoordinateTransformation(srs_4326(), self.srs))
        return g

    def warp_kwargs(self):
        """Keyword arguments for gdal.Warp onto this grid."""
        return dict(outputBounds=self.bounds, xRes=RES, yRes=RES,
                    dstSRS=self.wkt, targetAlignedPixels=False)

    # ---- AOI mask
    def mask(self):
        """Boolean array, True inside the AOI polygon."""
        import numpy as np
        mem = gdal.GetDriverByName("MEM").Create(
            "", self.width, self.height, 1, gdal.GDT_Byte)
        mem.SetGeoTransform(self.geotransform)
        mem.SetProjection(self.wkt)
        src = ogr.GetDriverByName("Memory").CreateDataSource("aoi")
        lyr = src.CreateLayer("aoi", self.srs, ogr.wkbUnknown)
        f = ogr.Feature(lyr.GetLayerDefn())
        f.SetGeometry(self.aoi_geom())
        lyr.CreateFeature(f)
        gdal.RasterizeLayer(mem, [1], lyr, burn_values=[1],
                            options=["ALL_TOUCHED=TRUE"])
        return mem.GetRasterBand(1).ReadAsArray().astype(np.bool_)

    # ---- output
    def create(self, path, bands=1, dtype=gdal.GDT_Float32, nodata=NODATA):
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        ds = gdal.GetDriverByName("GTiff").Create(
            path, self.width, self.height, bands, dtype,
            options=["COMPRESS=DEFLATE", "TILED=YES", "BIGTIFF=IF_SAFER",
                     "PREDICTOR=%d" % (3 if dtype == gdal.GDT_Float32
                                       else 2)])
        ds.SetGeoTransform(self.geotransform)
        ds.SetProjection(self.wkt)
        if nodata is not None:
            for i in range(1, bands + 1):
                ds.GetRasterBand(i).SetNoDataValue(nodata)
        return ds

    def write(self, path, array, nodata=NODATA, dtype=gdal.GDT_Float32,
              description="", metadata=None):
        ds = self.create(path, 1, dtype, nodata)
        b = ds.GetRasterBand(1)
        b.WriteArray(array)
        if description:
            b.SetDescription(description)
        if metadata:
            ds.SetMetadata({k: str(v) for k, v in metadata.items()})
        ds.FlushCache()
        ds = None
        return path

    # ---- persistence
    def to_dict(self):
        return {"epsg": self.epsg, "minx": self.minx, "maxy": self.maxy,
                "width": self.width, "height": self.height,
                "aoi_wkt_4326": self.aoi_wkt_4326}

    def save(self, folder):
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, GRID_FILE), "w",
                  encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=1)

    @classmethod
    def load(cls, folder):
        p = os.path.join(folder, GRID_FILE)
        if not os.path.exists(p):
            return None
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        return cls(d["epsg"], d["minx"], d["maxy"], d["width"],
                   d["height"], d["aoi_wkt_4326"])

    def same_as(self, other):
        return other is not None and self.to_dict() == other.to_dict()

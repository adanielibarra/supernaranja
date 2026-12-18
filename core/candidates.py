"""From the evergreen map to citrus candidates, their areas and their
accuracy.

step 4  candidates():  evergreen classes inside the search zone, small
                       clumps removed (sieve), polygons with their area
        areas_by_group(): candidate hectares per municipality (or any
                       polygon layer and field)
step 5  sample():      stratified random points (candidate / rest of the
                       zone) to label by eye on high-resolution imagery
        accuracy():    accuracy and area of citrus with its 95 % interval,
                       with the stratified estimators of Olofsson et al.
                       (2014), the strata being the two classes of the map

Only GDAL/OGR and numpy, which come with QGIS. accuracy_from_counts() is
plain Python so it can be checked without GDAL.
"""

import csv
import json
import math
import os

import numpy as np

CANDIDATE = 1
REST = 0
OUT = 255
# labels for the sample points (value stored, Spanish, English)
LABELS = [
    ("citrico", "Cítrico", "Citrus"),
    ("otro_frutal", "Otro frutal (mango, aguacate...)",
     "Other fruit tree (mango, avocado...)"),
    ("cultivo_anual", "Cultivo anual o caña", "Annual crop or sugar cane"),
    ("monte", "Monte, matorral o ribera", "Forest, scrub or riparian"),
    ("otro", "Otro (urbano, agua, suelo...)", "Other (urban, water, soil...)"),
    ("dudoso", "Dudoso (no se ve bien)", "Unsure (cannot tell)"),
]
TARGET = "citrico"
SKIP = ("dudoso", "", None)
STRATA = {CANDIDATE: "candidato", REST: "resto"}
SAMPLE_INFO = "muestra.json"


def _gdal():
    from osgeo import gdal, ogr, osr
    gdal.UseExceptions()
    return gdal, ogr, osr


def out_dir(folder):
    d = os.path.join(folder, "candidatos")
    os.makedirs(d, exist_ok=True)
    return d


def _rasterize_zone(ds, zone_path):
    """1 inside the search zone, 0 outside, on the grid of ds."""
    gdal, ogr, _ = _gdal()
    mem = gdal.GetDriverByName("MEM").Create(
        "", ds.RasterXSize, ds.RasterYSize, 1, gdal.GDT_Byte)
    mem.SetGeoTransform(ds.GetGeoTransform())
    mem.SetProjection(ds.GetProjection())
    src = ogr.Open(zone_path)
    if src is None:
        raise ValueError("zone not found: %s" % zone_path)
    for i in range(src.GetLayerCount()):
        gdal.RasterizeLayer(mem, [1], src.GetLayer(i), burn_values=[1])
    return mem.GetRasterBand(1).ReadAsArray().astype(bool)


def candidates(class_tif, zone_path, folder, values=(1,), min_ha=0.5,
               log=None):
    """Candidate map (raster) and polygons (GeoPackage).

    class_tif: evergreen classes from step 3 (perennes_*.tif).
    values: classes that count as candidates (1 = evergreen broadleaf).
    min_ha: clumps smaller than this are removed, and holes smaller than
    this inside a clump are filled (GDAL sieve, 8 neighbours).
    Returns dict with paths, number of polygons and hectares."""
    gdal, ogr, osr = _gdal()
    log = log or (lambda m: None)
    d = out_dir(folder)
    ds = gdal.Open(class_tif)
    gt = ds.GetGeoTransform()
    px_ha = abs(gt[1] * gt[5]) / 1e4
    cls = ds.GetRasterBand(1).ReadAsArray()
    zone = _rasterize_zone(ds, zone_path)
    valid = zone & (cls != OUT)
    cand = np.isin(cls, list(values)) & valid
    log("zone: %.1f ha, evergreen in zone before cleaning: %.1f ha"
        % (zone.sum() * px_ha, cand.sum() * px_ha))

    mem = gdal.GetDriverByName("MEM").Create(
        "", ds.RasterXSize, ds.RasterYSize, 1, gdal.GDT_Byte)
    mem.SetGeoTransform(gt)
    mem.SetProjection(ds.GetProjection())
    band = mem.GetRasterBand(1)
    band.WriteArray(cand.astype(np.uint8))
    thr = max(1, int(round(min_ha / px_ha)))
    if thr > 1:
        gdal.SieveFilter(band, None, band, thr, 8)
    cand = (band.ReadAsArray() == 1) & valid

    # candidate raster: 1 candidate, 0 rest of the zone, 255 out
    out = np.full(cls.shape, OUT, np.uint8)
    out[valid] = REST
    out[cand] = CANDIDATE
    tif = os.path.join(d, "candidatos.tif")
    gt_ds = gdal.GetDriverByName("GTiff").Create(
        tif, ds.RasterXSize, ds.RasterYSize, 1, gdal.GDT_Byte,
        options=["COMPRESS=DEFLATE", "TILED=YES"])
    gt_ds.SetGeoTransform(gt)
    gt_ds.SetProjection(ds.GetProjection())
    b = gt_ds.GetRasterBand(1)
    b.SetNoDataValue(OUT)
    b.WriteArray(out)
    gt_ds.FlushCache()
    gt_ds = None

    # polygons of the candidate pixels
    band.WriteArray(cand.astype(np.uint8))
    gpkg = os.path.join(d, "candidatos_citricos.gpkg")
    if os.path.exists(gpkg):
        ogr.GetDriverByName("GPKG").DeleteDataSource(gpkg)
    srs = osr.SpatialReference()
    srs.ImportFromWkt(ds.GetProjection())
    vds = ogr.GetDriverByName("GPKG").CreateDataSource(gpkg)
    lyr = vds.CreateLayer("candidatos", srs, ogr.wkbPolygon)
    lyr.CreateField(ogr.FieldDefn("valor", ogr.OFTInteger))
    gdal.Polygonize(band, band, lyr, 0, ["8CONNECTED=8"])
    lyr.CreateField(ogr.FieldDefn("id", ogr.OFTInteger))
    fd = ogr.FieldDefn("ha", ogr.OFTReal)
    fd.SetPrecision(3)
    lyr.CreateField(fd)
    n, total = 0, 0.0
    lyr.StartTransaction()
    for f in lyr:
        n += 1
        a = f.GetGeometryRef().GetArea() / 1e4
        total += a
        f.SetField("id", n)
        f.SetField("ha", round(a, 3))
        lyr.SetFeature(f)
    lyr.CommitTransaction()
    lyr.DeleteField(lyr.GetLayerDefn().GetFieldIndex("valor"))
    vds = None
    log("candidates: %d polygons, %.1f ha" % (n, total))
    return {"raster": tif, "polygons": gpkg, "n": n, "ha": total,
            "zone_ha": float(zone.sum() * px_ha),
            "pixel_ha": px_ha}


def areas_by_group(cand_tif, group_path, field):
    """Candidate hectares per value of field in a polygon file (any CRS;
    GDAL reprojects while rasterising). Returns [(value, ha), ...]
    sorted by area, and the hectares that fall outside every group."""
    gdal, ogr, _ = _gdal()
    ds = gdal.Open(cand_tif)
    gt = ds.GetGeoTransform()
    px_ha = abs(gt[1] * gt[5]) / 1e4
    cand = ds.GetRasterBand(1).ReadAsArray() == CANDIDATE
    src = ogr.Open(group_path)
    lyr = src.GetLayer(0)
    names = {}
    mem = gdal.GetDriverByName("MEM").Create(
        "", ds.RasterXSize, ds.RasterYSize, 1, gdal.GDT_Int32)
    mem.SetGeoTransform(gt)
    mem.SetProjection(ds.GetProjection())
    # vector MEM driver since GDAL 3.11; "Memory" before (QGIS 3.28 ships
    # older GDAL)
    drv = ogr.GetDriverByName("MEM")
    if drv is None or not drv.GetMetadataItem("DCAP_VECTOR"):
        drv = ogr.GetDriverByName("Memory")
    tmp = drv.CreateDataSource("g")
    tl = tmp.CreateLayer("g", lyr.GetSpatialRef(), ogr.wkbUnknown)
    tl.CreateField(ogr.FieldDefn("gid", ogr.OFTInteger))
    for k, f in enumerate(lyr, start=1):
        names[k] = f.GetField(field)
        nf = ogr.Feature(tl.GetLayerDefn())
        nf.SetField("gid", k)
        g = f.GetGeometryRef()
        if g is not None:
            nf.SetGeometry(g.Clone())
        tl.CreateFeature(nf)
    gdal.RasterizeLayer(mem, [1], tl, options=["ATTRIBUTE=gid"])
    gid = mem.GetRasterBand(1).ReadAsArray()
    counts = np.bincount(gid[cand].ravel(), minlength=len(names) + 1)
    by = {}
    for k, v in names.items():
        by[v] = by.get(v, 0.0) + counts[k] * px_ha
    rows = sorted(((k, v) for k, v in by.items() if v > 0),
                  key=lambda r: -r[1])
    return rows, float(counts[0] * px_ha)


def write_areas_csv(rows, outside, path, field):
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow([field, "ha"])
        for k, v in rows:
            w.writerow([k, ("%.2f" % v).replace(".", ",")])
        if outside > 0:
            w.writerow(["(fuera)", ("%.2f" % outside).replace(".", ",")])
    return path


# ------------------------------------------------------------- step 5
def sample(cand_tif, folder, n_cand=100, n_rest=100, seed=2026):
    """Stratified random points at pixel centres. Writes
    muestra_validacion.gpkg (field clase_real to fill in) and
    muestra.json (pixels per stratum, needed for the area estimate)."""
    gdal, ogr, osr = _gdal()
    d = out_dir(folder)
    ds = gdal.Open(cand_tif)
    gt = ds.GetGeoTransform()
    a = ds.GetRasterBand(1).ReadAsArray()
    rng = np.random.default_rng(int(seed))
    gpkg = os.path.join(d, "muestra_validacion.gpkg")
    if os.path.exists(gpkg):
        ogr.GetDriverByName("GPKG").DeleteDataSource(gpkg)
    srs = osr.SpatialReference()
    srs.ImportFromWkt(ds.GetProjection())
    vds = ogr.GetDriverByName("GPKG").CreateDataSource(gpkg)
    lyr = vds.CreateLayer("muestra", srs, ogr.wkbPoint)
    for nm, t in (("id", ogr.OFTInteger), ("estrato", ogr.OFTString),
                  ("clase_real", ogr.OFTString), ("notas", ogr.OFTString)):
        lyr.CreateField(ogr.FieldDefn(nm, t))
    info = {"pixel_ha": abs(gt[1] * gt[5]) / 1e4, "seed": int(seed),
            "strata": {}}
    k = 0
    lyr.StartTransaction()
    for value, n in ((CANDIDATE, n_cand), (REST, n_rest)):
        idx = np.flatnonzero(a.ravel() == value)
        info["strata"][STRATA[value]] = {"pixels": int(idx.size),
                                         "points": 0}
        if idx.size == 0 or n <= 0:
            continue
        pick = rng.choice(idx, size=min(n, idx.size), replace=False)
        info["strata"][STRATA[value]]["points"] = int(pick.size)
        rows, cols = np.divmod(pick, a.shape[1])
        for r, c in zip(rows, cols):
            k += 1
            x = gt[0] + (c + 0.5) * gt[1] + (r + 0.5) * gt[2]
            y = gt[3] + (c + 0.5) * gt[4] + (r + 0.5) * gt[5]
            f = ogr.Feature(lyr.GetLayerDefn())
            g = ogr.Geometry(ogr.wkbPoint)
            g.AddPoint_2D(float(x), float(y))
            f.SetGeometry(g)
            f.SetField("id", k)
            f.SetField("estrato", STRATA[value])
            lyr.CreateFeature(f)
    lyr.CommitTransaction()
    vds = None
    with open(os.path.join(d, SAMPLE_INFO), "w", encoding="utf-8") as fh:
        json.dump(info, fh, indent=1)
    return gpkg, info


def read_labels(gpkg):
    """{'candidato': [labels...], 'resto': [...]} from the sample layer."""
    _, ogr, _ = _gdal()
    src = ogr.Open(gpkg)
    lyr = src.GetLayer(0)
    out = {v: [] for v in STRATA.values()}
    for f in lyr:
        s = f.GetField("estrato")
        if s in out:
            out[s].append((f.GetField("clase_real") or "").strip())
    return out


def accuracy_from_counts(strata):
    """strata: {name: {'pixels': N_h, 'pixel_ha': a, 'labels': [...]}},
    names 'candidato' and 'resto'. Points labelled 'dudoso' or left empty
    are not used. Stratified estimators (Olofsson et al. 2014, eqs. 2-11)
    with the map classes as strata; 95 % intervals = 1.96 standard
    errors."""
    tot_px = sum(s["pixels"] for s in strata.values())
    if tot_px == 0:
        raise ValueError("empty strata")
    a_px = next(iter(strata.values()))["pixel_ha"]
    res = {"strata": {}, "breakdown": {}}
    p_cit = {}
    var_area = 0.0
    for nm, s in strata.items():
        lab = [x for x in s["labels"] if x not in SKIP]
        n = len(lab)
        c = sum(1 for x in lab if x == TARGET)
        p = c / n if n else float("nan")
        p_cit[nm] = p
        w = s["pixels"] / tot_px
        res["strata"][nm] = {"pixels": s["pixels"], "ha": s["pixels"] * a_px,
                             "weight": w, "n": n, "citrus": c,
                             "unused": len(s["labels"]) - n,
                             "p_citrus": p}
        res["breakdown"][nm] = {}
        for x in lab:
            res["breakdown"][nm][x] = res["breakdown"][nm].get(x, 0) + 1
        if n > 1:
            var_area += (s["pixels"] * a_px) ** 2 * p * (1 - p) / (n - 1)
    pc, pr = p_cit.get("candidato", float("nan")), p_cit.get("resto",
                                                           float("nan"))
    wc = res["strata"].get("candidato", {}).get("weight", 0.0)
    wr = res["strata"].get("resto", {}).get("weight", 0.0)
    area = sum(s["pixels"] * a_px * p_cit[nm] for nm, s in strata.items())
    est_c = wc * pc
    est_r = wr * pr
    res["user_acc"] = pc                       # of the candidates, citrus
    res["producer_acc"] = (est_c / (est_c + est_r)
                           if (est_c + est_r) > 0 else float("nan"))
    res["overall_acc"] = wc * pc + wr * (1 - pr)
    res["mapped_ha"] = res["strata"].get("candidato", {}).get("ha", 0.0)
    res["citrus_ha"] = area
    res["citrus_ci95"] = 1.96 * math.sqrt(var_area)
    res["total_ha"] = tot_px * a_px
    return res


def accuracy(gpkg, folder):
    d = out_dir(folder)
    with open(os.path.join(d, SAMPLE_INFO), encoding="utf-8") as fh:
        info = json.load(fh)
    labels = read_labels(gpkg)
    strata = {nm: {"pixels": info["strata"][nm]["pixels"],
                   "pixel_ha": info["pixel_ha"], "labels": labels[nm]}
              for nm in info["strata"]}
    res = accuracy_from_counts(strata)
    path = os.path.join(d, "exactitud.csv")
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        f = lambda v: ("%.4f" % v).replace(".", ",")  # noqa: E731
        w.writerow(["medida", "valor"])
        for k in ("overall_acc", "user_acc", "producer_acc", "mapped_ha",
                  "citrus_ha", "citrus_ci95", "total_ha"):
            w.writerow([k, f(res[k])])
        w.writerow([])
        w.writerow(["estrato", "pixeles", "ha", "peso", "puntos_usados",
                    "citrico", "no_usados"])
        for nm, s in res["strata"].items():
            w.writerow([nm, s["pixels"], f(s["ha"]), f(s["weight"]), s["n"],
                        s["citrus"], s["unused"]])
        w.writerow([])
        w.writerow(["estrato", "clase_real", "puntos"])
        for nm, b in res["breakdown"].items():
            for k, v in sorted(b.items()):
                w.writerow([nm, k, v])
    res["csv"] = path
    return res

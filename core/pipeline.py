"""The three steps, without QGIS (so they can be tested in plain Python).

step 1  run_images:     both Sentinel-2 windows -> passes -> composites
step 2  run_evergreen:  composites -> evergreen map
step 3  run_deciduous:  composites (+ Sentinel-1 VH, + canopy height)
                        -> evergreen / seasonal / deciduous woody map
Every step writes its settings to parametros.json.
"""

import os

import numpy as np
from osgeo import gdal

from . import blocks, chm, classify, composite, dem, params, s1, s2
from .grid import Grid
from .i18n import tr

WINDOWS = ("seca", "lluvias")


class Cancelled(Exception):
    pass


def _noop(*_):
    return None


# ------------------------------------------------------------- step 1
def run_images(grid, folder, windows, collection_key, max_cloud, min_clear,
               indices, post_json, gdal_opts=None, valid_scl=(4, 5),
               log=None, cancel=None, progress=None):
    """windows: {'seca': (from, to), 'lluvias': (from, to)} as yyyy-mm-dd.
    Returns a dict with composites per window and the scene records."""
    log = log or _noop
    progress = progress or _noop
    cancel = cancel or (lambda: False)
    old = Grid.load(folder)
    if old is not None and not grid.same_as(old):
        raise ValueError(tr("pl.othergrid", folder))
    grid.save(folder)
    mask = blocks.Mask(grid, folder)
    if mask.count(grid) == 0:
        raise ValueError(tr("pl.emptymask"))
    records = []
    out = {"composites": {}, "records": records}
    s2dir = os.path.join(folder, "s2")
    for wi, win in enumerate(WINDOWS):
        d0, d1 = windows[win]
        log(tr("pl.search", tr("win." + win), d0, d1))
        groups = s2.search_passes(grid, d0, d1, collection_key, max_cloud,
                                  post_json)
        log(tr("pl.found", len(groups)))
        for k, g in enumerate(groups):
            if cancel():
                raise Cancelled()
            progress(100.0 * (wi + k / max(1, len(groups))) / 2.6)
            try:
                rec = s2.download_pass(g, grid, mask, s2dir, win, min_clear,
                                       gdal_opts, log)
            except s2.PassSkipped as e:
                rec = e.args[1] if len(e.args) > 1 else {"window": win}
                rec["reason"] = e.args[0]
                log("  " + tr("pl.skipped", s2.pass_tag(g), e.args[0]))
            except Cancelled:
                raise
            except Exception as e:  # network / GDAL: keep going
                rec = {"window": win, "tag": s2.pass_tag(g),
                       "date": g[0].date, "status": "error",
                       "reason": str(e)}
                log("  " + tr("pl.error", s2.pass_tag(g), e))
            records.append(rec)
        composite.write_manifest(folder, records)
    for wi, win in enumerate(WINDOWS):
        files = [os.path.join(s2dir, r["file"]) for r in records
                 if r.get("window") == win and r.get("status") == "ok"]
        log(tr("pl.composite", tr("win." + win), len(files)))
        if not files:
            raise ValueError(tr("cp.nofiles", tr("win." + win)))
        progress(100.0 * (2 + wi * 0.3) / 2.6)
        out["composites"][win] = composite.make_composites(
            grid, folder, win, files, indices, valid_scl, log=log,
            cancel=cancel)
    progress(100)
    params.save_section(folder, "imagenes", {
        "seca": "%s/%s" % windows["seca"],
        "lluvias": "%s/%s" % windows["lluvias"],
        "collection": collection_key, "max_cloud_tile_pct": max_cloud,
        "min_clear_aoi_pct": round(100 * min_clear, 1),
        "valid_scl": list(valid_scl), "indices": list(indices),
        "grid_epsg": grid.epsg, "grid_area_km2": round(grid.area_km2, 1),
        "passes_ok": {w: sum(1 for r in records if r.get("window") == w
                             and r.get("status") == "ok") for w in WINDOWS},
    })
    return out


# ------------------------------------------------------------- helpers
def _comp(folder, index, win):
    p = composite.comp_path(folder, index, win)
    if not os.path.exists(p):
        raise ValueError(tr("pl.nocomp", index, tr("win." + win)))
    return p


def _dry_mid_doy(folder):
    """Day of year of the middle of the dry window (for the sun)."""
    from datetime import date
    try:
        a, b = params.load(folder)["imagenes"]["seca"].split("/")
        d0, d1 = date.fromisoformat(a), date.fromisoformat(b)
        mid = d0 + (d1 - d0) / 2
        return mid.timetuple().tm_yday
    except Exception:
        return 105  # mid April


def ogr_centroid_lat(grid):
    from osgeo import ogr
    return ogr.CreateGeometryFromWkt(grid.aoi_wkt_4326).Centroid().GetY()


class Evergreen:
    """Evergreen rule applied strip by strip. Prepares the inputs (and the
    DEM if needed), works out the thresholds (Otsu on a random sample of
    the whole area when asked) and returns the classes of any strip."""

    def __init__(self, folder, cfg, grid, gdal_opts=None, log=_noop):
        self.cfg, self.grid, self.log = cfg, grid, log
        g = cfg["green_index"]
        paths = {"gdry": _comp(folder, g, "seca"),
                 "gwet": _comp(folder, g, "lluvias"),
                 "ndmi": _comp(folder, "NDMI", "seca")
                 if cfg.get("use_ndmi") else None,
                 "bsi": _comp(folder, "BSI", "seca")
                 if cfg.get("use_bsi") else None,
                 "nir": None, "dem": None}
        self.sun = None
        if cfg.get("conifers"):
            paths["nir"] = _comp(folder, "NIR", "seca")
            if cfg.get("use_dem") or cfg.get("shade_flag"):
                log(tr("dem.fetch"))
                paths["dem"] = dem.fetch(grid, folder, gdal_opts, log)
                if cfg.get("shade_flag"):
                    self.sun = (ogr_centroid_lat(grid), _dry_mid_doy(folder))
                    zen, az = dem.sun_position(*self.sun)
                    log(tr("dem.sun", zen, az))
        self.paths = paths
        self.R = blocks.open_readers(paths)
        min_obs = int(cfg.get("min_obs", classify.MIN_OBS_DEFAULT) or 0)
        self.nobs = ([blocks.Reader(composite.nobs_path(folder, w), raw=True)
                      for w in WINDOWS
                      if os.path.exists(composite.nobs_path(folder, w))]
                     if min_obs else [])
        self.min_obs = min_obs
        self.thr = self._thresholds()

    # -- inputs of one strip
    def inputs(self, row0, n):
        R = self.R
        d = {"g_dry": R["gdry"].read(row0, n),
             "g_wet": R["gwet"].read(row0, n),
             "ndmi": R["ndmi"].read(row0, n) if R["ndmi"] else None,
             "bsi": R["bsi"].read(row0, n) if R["bsi"] else None,
             "nir": R["nir"].read(row0, n) if R["nir"] else None,
             "elev": None, "shade": None, "ri": None, "dubious": None}
        if R["dem"] is not None:
            z = R["dem"].read_padded(row0, n, 1)
            d["elev"] = z[1:-1]
            if self.sun is not None:
                ri, _ = dem.relative_illumination(z, *self.sun)
                d["ri"] = ri[1:-1]
                d["shade"] = np.isfinite(d["ri"]) & (d["ri"] < dem.SHADE_RI)
        if self.nobs:
            bad = None
            for r in self.nobs:
                a = r.read(row0, n)
                b = (a >= 0) & (a < self.min_obs)
                bad = b if bad is None else (bad | b)
            d["dubious"] = bad
        return d

    def _manual(self):
        c, g = self.cfg, self.cfg["green_index"]
        thr = {"green": float(c.get("t_green",
                                    classify.GREEN_DEFAULT.get(g, 0.3)))}
        if c.get("use_ndmi"):
            thr["ndmi"] = float(c.get("t_ndmi", classify.NDMI_DEFAULT))
        if c.get("use_bsi"):
            thr["bsi"] = float(c.get("t_bsi", classify.BSI_DEFAULT))
        if c.get("conifers"):
            thr["nir"] = float(c.get("t_nir", classify.NIR_DEFAULT))
        return thr

    def _thresholds(self):
        thr = self._manual()
        if self.cfg.get("mode") != "otsu":
            return thr
        grid, total = self.grid, self.grid.width * self.grid.height
        s_low, s_ndmi = blocks.Sampler(total), blocks.Sampler(total, seed=1)
        for row0, n in blocks.blocks(grid, 4):
            d = self.inputs(row0, n)
            ok = np.isfinite(d["g_dry"]) & np.isfinite(d["g_wet"])
            s_low.add(np.fmin(d["g_dry"], d["g_wet"]), ok)
            if d["ndmi"] is not None:
                s_ndmi.add(d["ndmi"], ok)
        thr["green"] = classify._thr("otsu", 0, s_low.values(),
                                     "green(min)", self.log)
        if self.cfg.get("use_ndmi"):
            thr["ndmi"] = classify._thr("otsu", 0, s_ndmi.values(),
                                        "NDMI(dry)", self.log)
        if self.cfg.get("conifers"):
            # second pass: NIR only among the evergreen pixels
            s_nir = blocks.Sampler(total, seed=2)
            for row0, n in blocks.blocks(grid, 4):
                d = self.inputs(row0, n)
                cls = self._classify(d, dict(thr, nir=-1e9))
                s_nir.add(d["nir"], np.isin(cls, classify.EVERGREEN_ALL))
            thr["nir"] = classify._thr("otsu", 0, s_nir.values(),
                                       "NIR(dry, evergreen)", self.log)
        return thr

    def _classify(self, d, thr):
        c = self.cfg
        cls, _ = classify.evergreen(
            d["g_dry"], d["g_wet"], d["ndmi"], d["bsi"], mode="manual",
            t_green=thr["green"], t_ndmi=thr.get("ndmi", 0),
            t_bsi=thr.get("bsi", 0), nir_dry=d["nir"],
            t_nir=thr.get("nir", 0), elev=d["elev"],
            z_min=c.get("z_min") if c.get("use_dem") else None,
            shade=d["shade"], dubious=d["dubious"])
        return cls

    def block(self, row0, n):
        """(classes, inputs) of a strip."""
        d = self.inputs(row0, n)
        return self._classify(d, self.thr), d

    def thresholds_used(self):
        t = dict(self.thr)
        if self.cfg.get("conifers") and self.cfg.get("use_dem"):
            t["z_min"] = float(self.cfg.get("z_min"))
        return t


def evergreen_entries(cfg):
    """Legend of the evergreen classes for the .qml."""
    con = bool(cfg.get("conifers"))
    e = [(classify.EVERGREEN, "#1b7837",
          tr("cl.broadleaf") if con else tr("cl.evergreen"))]
    if con:
        e.append((classify.CONIFER, "#0b3d4f", tr("cl.conifer")))
        if cfg.get("shade_flag"):
            e.append((classify.CONIFER_SHADE, "#6f8f99",
                      tr("cl.conifer.shade")))
    return e


def _dubious_entry(cfg):
    return (classify.DUBIOUS, "#c51b7d", tr("cl.dubious", cfg.get(
        "min_obs", classify.MIN_OBS_DEFAULT)))


def _res(folder, name):
    return os.path.join(folder, "resultados", name + ".tif")


def _ramp_from_sample(path, grid, pcts=(1, 99), colours=None):
    r = blocks.Reader(path)
    smp = blocks.Sampler(grid.width * grid.height, 100_000)
    for row0, n in blocks.blocks(grid):
        smp.add(r.read(row0, n))
    r.close()
    v = smp.values()
    if v.size:
        lo, hi = np.percentile(v, pcts)
        kw = {"colours": colours} if colours else {}
        classify.write_ramp_qml(path, float(lo), float(hi), **kw)
    return path


def _collecting(log):
    """Wrap log so the warning lines ('  ! ...') are also kept, to be
    saved in parametros.json and shown in the report."""
    warns = []

    def f(m):
        if str(m).strip().startswith("!"):
            warns.append(str(m).strip().lstrip("! ").strip())
        log(m)
    return f, warns


def _log_areas(log, entries, counter):
    out = {}
    for v, _, lab in entries:
        a = counter.ha(v)
        out[int(v)] = a
        if a:
            log(tr("pl.area", lab, a))
    return out


# ------------------------------------------------------------- step 2
def run_evergreen(folder, cfg, gdal_opts=None, log=None):
    """cfg: green_index, mode ('metrics'|'manual'|'otsu'), use_ndmi,
    use_bsi, t_green, t_ndmi, t_bsi, min_obs, conifers, t_nir, use_dem,
    z_min, shade_flag. Works strip by strip. Returns {'files': [...]}."""
    log, warns = _collecting(log or _noop)
    grid = Grid.load(folder)
    if grid is None:
        raise ValueError(tr("pl.nogrid", folder))
    ev = Evergreen(folder, cfg, grid, gdal_opts, log)
    g = cfg["green_index"]
    classes = cfg.get("mode") != "metrics"
    w_low = blocks.Writer(grid, _res(folder, "%s_minimo_estacional" % g),
                          description="%s min(dry, wet)" % g)
    w_ri = (blocks.Writer(grid, _res(folder, "iluminacion_relativa"),
                          description="relative illumination")
            if ev.sun is not None else None)
    path = _res(folder, "perennes_%s" % cfg.get("mode"))
    w_cls = (blocks.Writer(grid, path, gdal.GDT_Byte, classify.OUT,
                           "evergreen") if classes else None)
    counter = blocks.Counter()
    for row0, n in blocks.blocks(grid, 6):
        cls, d = ev.block(row0, n)
        w_low.write(row0, np.fmin(d["g_dry"], d["g_wet"]))
        if w_ri:
            w_ri.write(row0, d["ri"])
        if w_cls:
            w_cls.write(row0, cls)
            counter.add(cls)
    files = [w_low.close(overviews="AVERAGE")]
    classify.write_ramp_qml(files[0], -0.1, 0.7)
    if ev.paths["dem"]:
        files.append(_ramp_from_sample(ev.paths["dem"], grid,
                                       colours=("#2b83ba", "#ffffbf",
                                                "#d7191c")))
    if w_ri:
        files.append(w_ri.close(overviews="AVERAGE"))
        classify.write_ramp_qml(files[-1], 0.3, 1.3)
    res = {"files": files, "thresholds": {}, "areas_ha": {}}
    thr = ev.thresholds_used()
    if w_cls:
        w_cls.close(overviews="NEAREST")
        entries = ([(0, "#e9e4d4", tr("cl.other"))] + evergreen_entries(cfg)
                   + [_dubious_entry(cfg)])
        classify.write_paletted_qml(path, entries)
        files.append(path)
        res["thresholds"] = thr
        res["areas_ha"] = _log_areas(log, entries[1:], counter)
    params.save_section(folder, "perennes", dict(
        cfg, warnings=warns,
        thresholds_used={k: round(v, 4) for k, v in thr.items()}
        if classes else {}))
    return res


# ------------------------------------------------------------- step 3
def _deciduous_thresholds(cfg, ev, R, grid, log):
    thr = {"wet": float(cfg.get("t_wet", 0.30)),
           "diff": float(cfg.get("t_diff", classify.DIFF_DEFAULT))}
    if R.get("vh"):
        thr["vh"] = float(cfg.get("t_vh", classify.VH_DEFAULT))
    if cfg.get("mode") == "otsu":
        total = grid.width * grid.height
        s = {k: blocks.Sampler(total, seed=i)
             for i, k in enumerate(("wet", "diff", "vh"))}
        for row0, n in blocks.blocks(grid, 4):
            gd, gw = ev.R["gdry"].read(row0, n), ev.R["gwet"].read(row0, n)
            ok = np.isfinite(gd) & np.isfinite(gw)
            s["wet"].add(gw, ok)
            s["diff"].add(gw - gd, ok)
            if R.get("vh"):
                s["vh"].add(R["vh"].read(row0, n), ok)
        thr["wet"] = classify._thr("otsu", 0, s["wet"].values(),
                                   "green(wet)", log)
        thr["diff"] = classify._thr("otsu", 0, s["diff"].values(),
                                    "wet-dry", log)
        if R.get("vh"):
            thr["vh"] = classify._thr("otsu", 0, s["vh"].values(),
                                      "VH(dry) dB", log)
    return thr


def run_deciduous(folder, cfg, ev_cfg, post_json=None, get_json=None,
                  gdal_opts=None, log=None, cancel=None, progress=None):
    """cfg: mode, t_wet, t_diff, use_s1, pc_key, orbit, s1_window,
    t_vh, use_height, h_min, split_height, h_tall. ev_cfg: the evergreen
    settings (tab 2). Works strip by strip."""
    log, warns = _collecting(log or _noop)
    progress = progress or _noop
    cancel = cancel or (lambda: False)
    grid = Grid.load(folder)
    if grid is None:
        raise ValueError(tr("pl.nogrid", folder))
    ev = Evergreen(folder, ev_cfg, grid, gdal_opts, _noop)
    info, R = {}, {"vh": None, "h": None}
    win = cfg.get("s1_window", "seca")
    if cfg.get("use_s1"):
        d0, d1 = cfg["s1_dates"]
        log(tr("s1.search", d0, d1))
        items = s1.search(grid.bbox_4326(), d0, d1, post_json,
                          orbit=cfg.get("orbit") or None)
        log(tr("s1.found", len(items)))
        if not items:
            raise ValueError(tr("s1.noscenes"))
        token = s1.get_token(cfg.get("pc_key", ""), get_json)
        files = []
        for k, it in enumerate(items):
            if cancel():
                raise Cancelled()
            progress(70.0 * k / len(items))
            try:
                p = s1.download_scene(it, token, grid,
                                      os.path.join(folder, "s1"), gdal_opts)
                if p:
                    files.append(p)
                    log("  S1 " + s1.scene_tag(it))
            except Exception as e:
                log("  " + tr("pl.error", s1.scene_tag(it), e))
        R["vh"] = blocks.Reader(s1.composite(grid, folder, win, files,
                                             cancel=cancel))
        info["s1_scenes"] = len(files)
    progress(75)
    if cfg.get("use_height"):
        log(tr("chm.fetch"))
        p, n = chm.fetch(grid, folder, gdal_opts, log)
        R["h"] = blocks.Reader(p)
        info["chm_tiles"] = n
    progress(80)
    thr = _deciduous_thresholds(cfg, ev, R, grid, log)
    classes = cfg.get("mode") != "metrics"
    gi = ev_cfg["green_index"]
    w_diff = blocks.Writer(grid, _res(folder, "%s_lluvias_menos_seca" % gi),
                           description="%s wet - dry" % gi)
    path = _res(folder, "arbolado_%s" % cfg.get("mode"))
    w_cls = (blocks.Writer(grid, path, gdal.GDT_Byte, classify.OUT,
                           "tree cover classes") if classes else None)
    counter = blocks.Counter()
    h_tall = cfg.get("h_tall") if cfg.get("split_height") else None
    for row0, n in blocks.blocks(grid, 8):
        if cancel():
            raise Cancelled()
        ev_cls, d = ev.block(row0, n)
        vh = R["vh"].read(row0, n) if R["vh"] else None
        h = R["h"].read(row0, n) if R["h"] else None
        cls, t, diff = classify.deciduous(
            d["g_dry"], d["g_wet"], ev_cls, vh, h, mode="manual",
            t_wet=thr["wet"], t_diff=thr["diff"],
            t_vh=thr.get("vh", classify.VH_DEFAULT),
            h_min=cfg.get("h_min", classify.HEIGHT_DEFAULT), h_tall=h_tall)
        w_diff.write(row0, diff)
        if w_cls:
            w_cls.write(row0, cls)
            counter.add(cls)
    if R["h"] is not None:
        thr["height"] = float(cfg.get("h_min", classify.HEIGHT_DEFAULT))
        if h_tall is not None:
            thr["tall"] = float(h_tall)
    files = [w_diff.close(overviews="AVERAGE")]
    classify.write_ramp_qml(files[0], -0.3, 0.5)
    # VH and height are already rasters in compuestos/: style them there
    if R["vh"] is not None:
        files.append(R["vh"].path)
        classify.write_ramp_qml(files[-1], -25, -10)
    if R["h"] is not None:
        files.append(R["h"].path)
        classify.write_ramp_qml(files[-1], 0, 15)
    res = {"files": files, "thresholds": {}, "areas_ha": {}, "info": info}
    if w_cls:
        w_cls.close(overviews="NEAREST")
        woody = R["vh"] is not None or R["h"] is not None
        split = R["h"] is not None and h_tall is not None
        ev_e = evergreen_entries(ev_cfg)
        if split:
            v, c, lab = ev_e[0]
            ev_e[0] = (v, c, lab + tr("cl.noheight"))
        entries = ([(0, "#e9e4d4", tr("cl.other"))] + ev_e
                   + [(classify.SEASONAL, "#f2e6a0", tr("cl.seasonal"))])
        if woody:
            entries.append((classify.DECIDUOUS_WOODY, "#b35806",
                            tr("cl.deciduous")
                            + (tr("cl.noheight") if split else "")))
        if split:
            hh = h_tall
            entries += [
                (classify.EVERGREEN_TALL, "#00441b", tr("cl.ev.tall", hh)),
                (classify.EVERGREEN_LOW, "#5aae61", tr("cl.ev.low", hh)),
                (classify.DECIDUOUS_TALL, "#7f3b08", tr("cl.de.tall", hh)),
                (classify.DECIDUOUS_LOW, "#e0a458", tr("cl.de.low", hh))]
        entries.append(_dubious_entry(ev_cfg))
        classify.write_paletted_qml(path, entries)
        files.append(path)
        res["thresholds"] = thr
        res["areas_ha"] = _log_areas(log, entries[1:], counter)
        if not woody:
            log(tr("pl.nowoody"))
    progress(100)
    safe = {k: v for k, v in cfg.items() if k != "pc_key"}  # never the key
    params.save_section(folder, "caducifolios", dict(
        safe, evergreen_settings=str(ev_cfg), warnings=warns, **info,
        thresholds_used={k: round(v, 4) for k, v in thr.items()}
        if classes else {}))
    return res

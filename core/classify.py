"""Rules that turn the season composites into maps.

Evergreen (tab 2), with G = the chosen greenness index:
    G_dry >= t_green  and  G_wet >= t_green
    [and NDMI_dry >= t_ndmi]          (optional: water in the canopy)
    [and BSI_dry < t_bsi]             (optional: no bare soil)
    conifer candidate (optional): evergreen and NIR_dry < t_nir
        [and elevation >= z_min]; "in shade" when the terrain-shade flag
        is set (dark only because of the slope)
    dubious: fewer than min_obs clear dates in either window

Deciduous (tab 3):
    G_wet >= t_wet  and  (G_wet - G_dry) >= t_diff  and  not evergreen
    -> "seasonal green" (deciduous trees, but also grass and rain-fed
       crops: with two dates they look the same)
    seasonal green and [VH_dry >= t_vh] and [height >= h_min]
    -> "deciduous woody candidate"
    optional tall / low split with the canopy height (mean of the 10 m
    pixel >= h_tall): evergreen and deciduous woody pixels become
    "tall" or "low". Low is NOT "orchard": scrub and low forest are low
    too; tall old orchards can be tall.

Threshold modes: 'metrics' (no map, only the metric rasters), 'manual'
(the values typed by the user) and 'otsu' (one threshold per variable
from its histogram inside the AOI; it assumes two groups in the area).
Default manual thresholds are starting points, not calibrated values.
"""

import os

import numpy as np

from .grid import NODATA

# starting points, to be adjusted with local knowledge or field data
GREEN_DEFAULT = {"OSAVI": 0.30, "MSAVI2": 0.30, "EVI2": 0.25, "EVI": 0.25,
                 "SAVI": 0.30, "NDVI": 0.45}
NDMI_DEFAULT = 0.05
BSI_DEFAULT = 0.05
DIFF_DEFAULT = 0.15
VH_DEFAULT = -18.0
HEIGHT_DEFAULT = 2.0
TALL_DEFAULT = 6.0
NIR_DEFAULT = 0.27
ZMIN_DEFAULT = 800.0
MIN_OBS_DEFAULT = 2

# class values of the maps
EVERGREEN = 1
SEASONAL = 2
DECIDUOUS_WOODY = 3
# with the tall / low split (needs canopy height)
EVERGREEN_TALL = 4
EVERGREEN_LOW = 5
DECIDUOUS_TALL = 6
DECIDUOUS_LOW = 7
CONIFER = 8
CONIFER_SHADE = 9
DUBIOUS = 254
EVERGREEN_ALL = (EVERGREEN, CONIFER, CONIFER_SHADE)
OUT = 255


def otsu(values, bins=256):
    """Otsu threshold of the finite values (between-class variance)."""
    v = np.asarray(values, dtype=np.float64)
    v = v[np.isfinite(v)]
    if v.size < 50:
        raise ValueError("too few pixels for Otsu (%d)" % v.size)
    lo, hi = np.percentile(v, [0.5, 99.5])
    if hi <= lo:
        raise ValueError("no spread in the values for Otsu")
    hist, edges = np.histogram(np.clip(v, lo, hi), bins=bins,
                               range=(lo, hi))
    centres = (edges[:-1] + edges[1:]) / 2
    w0 = np.cumsum(hist)
    w1 = w0[-1] - w0
    m = np.cumsum(hist * centres)
    with np.errstate(divide="ignore", invalid="ignore"):
        mu0 = m / w0
        mu1 = (m[-1] - m) / w1
        between = w0 * w1 * (mu0 - mu1) ** 2
    between[~np.isfinite(between)] = -1
    return float(centres[int(np.argmax(between))])


def bimodality_warning(values, thr):
    """Share of pixels on each side, to warn when Otsu split a single
    group (one side with less than 5 % of the pixels)."""
    v = np.asarray(values)
    v = v[np.isfinite(v)]
    if v.size == 0:
        return 0.0
    p = float((v >= thr).mean())
    return min(p, 1 - p)


def _thr(mode, manual, values, name, log):
    if mode == "otsu":
        t = otsu(values)
        share = bimodality_warning(values, t)
        log("Otsu %s = %.3f (%.1f %% / %.1f %%)" % (
            name, t, 100 * float((values[np.isfinite(values)] >= t).mean()),
            100 * float((values[np.isfinite(values)] < t).mean())))
        if share < 0.05:
            log("  ! Otsu %s: one side has %.1f %% of the pixels, the "
                "threshold may be meaningless" % (name, 100 * share))
        return t
    return float(manual)


def evergreen(g_dry, g_wet, ndmi_dry=None, bsi_dry=None, mode="manual",
              t_green=0.30, t_ndmi=NDMI_DEFAULT, t_bsi=BSI_DEFAULT,
              nir_dry=None, t_nir=NIR_DEFAULT, elev=None, z_min=None,
              shade=None, dubious=None, log=None):
    """Returns (class array uint8, thresholds dict).
    0 other, 1 evergreen (broadleaf if the conifer rule is on), 8 conifer
    candidate, 9 conifer candidate in terrain shade, 254 dubious (too few
    clear dates), 255 no data."""
    log = log or (lambda m: None)
    low = np.fmin(g_dry, g_wet)  # the lower of the two seasons
    thr = {"green": _thr(mode, t_green, low, "green(min)", log)}
    ok = np.isfinite(g_dry) & np.isfinite(g_wet)
    ev = ok & (g_dry >= thr["green"]) & (g_wet >= thr["green"])
    if ndmi_dry is not None:
        thr["ndmi"] = _thr(mode, t_ndmi, np.where(ok, ndmi_dry, np.nan),
                           "NDMI(dry)", log)
        ev &= np.isfinite(ndmi_dry) & (ndmi_dry >= thr["ndmi"])
    if bsi_dry is not None:
        # Otsu on BSI would split soil from everything else; the manual
        # value is used for this mask in both modes
        thr["bsi"] = float(t_bsi)
        ev &= ~(np.isfinite(bsi_dry) & (bsi_dry >= thr["bsi"]))
    out = np.zeros(g_dry.shape, np.uint8)
    out[ev] = EVERGREEN
    if nir_dry is not None:
        # Otsu only among the evergreen pixels: conifer vs broadleaf
        thr["nir"] = _thr(mode, t_nir, np.where(ev, nir_dry, np.nan),
                          "NIR(dry, evergreen)", log)
        con = ev & np.isfinite(nir_dry) & (nir_dry < thr["nir"])
        if elev is not None and z_min is not None:
            thr["z_min"] = float(z_min)  # fixed in metres in every mode
            con &= np.isfinite(elev) & (elev >= thr["z_min"])
        out[con] = CONIFER
        if shade is not None:
            out[con & shade] = CONIFER_SHADE
    if dubious is not None:
        out[dubious & ok] = DUBIOUS
    out[~ok] = OUT
    return out, thr


def deciduous(g_dry, g_wet, evergreen_map, vh_dry=None, height=None,
              mode="manual", t_wet=0.30, t_diff=DIFF_DEFAULT,
              t_vh=VH_DEFAULT, h_min=HEIGHT_DEFAULT, h_tall=None, log=None):
    """Combined map: 1 evergreen, 2 seasonal green (not confirmed woody),
    3 deciduous woody candidate, 0 other, 255 no data. With h_tall and a
    height array: 4/5 evergreen tall/low, 6/7 deciduous tall/low (pixels
    without height keep 1 or 3)."""
    log = log or (lambda m: None)
    ok = np.isfinite(g_dry) & np.isfinite(g_wet)
    diff = g_wet - g_dry
    thr = {"wet": _thr(mode, t_wet, np.where(ok, g_wet, np.nan),
                       "green(wet)", log),
           "diff": _thr(mode, t_diff, np.where(ok, diff, np.nan),
                        "wet-dry", log)}
    ev = np.isin(evergreen_map, EVERGREEN_ALL)
    seas = ok & ~ev & (g_wet >= thr["wet"]) & (diff >= thr["diff"])
    woody = seas.copy()
    tested = False
    if vh_dry is not None:
        thr["vh"] = _thr(mode, t_vh, np.where(ok, vh_dry, np.nan),
                         "VH(dry) dB", log)
        woody &= np.isfinite(vh_dry) & (vh_dry >= thr["vh"])
        tested = True
    if height is not None:
        thr["height"] = float(h_min)  # fixed in metres in every mode
        woody &= np.isfinite(height) & (height >= thr["height"])
        tested = True
    out = np.zeros(g_dry.shape, np.uint8)
    out[ev] = evergreen_map[ev]          # evergreen, conifer, conifer shade
    out[seas] = SEASONAL
    if tested:
        out[woody] = DECIDUOUS_WOODY
    if h_tall is not None and height is not None:
        thr["tall"] = float(h_tall)  # fixed in metres in every mode
        hv = np.isfinite(height)
        tall = hv & (height >= thr["tall"])
        low = hv & (height < thr["tall"])
        broad = evergreen_map == EVERGREEN  # conifers keep their class
        out[broad & tall] = EVERGREEN_TALL
        out[broad & low] = EVERGREEN_LOW
        if tested:
            out[woody & tall] = DECIDUOUS_TALL
            out[woody & low] = DECIDUOUS_LOW
    out[(evergreen_map == DUBIOUS) & ok] = DUBIOUS
    out[~ok] = OUT
    return out, thr, diff


def areas_ha(classes, values=(EVERGREEN, SEASONAL, DECIDUOUS_WOODY,
                              EVERGREEN_TALL, EVERGREEN_LOW,
                              DECIDUOUS_TALL, DECIDUOUS_LOW, CONIFER,
                              CONIFER_SHADE, DUBIOUS),
             pixel_m2=100.0):
    return {int(v): float((classes == v).sum()) * pixel_m2 / 1e4
            for v in values}


# ---------------------------------------------------------- QGIS styles
def write_paletted_qml(raster_path, entries):
    """Sidecar .qml so QGIS opens the map with colours and labels.
    entries: list of (value, '#rrggbb', label)."""
    from html import escape
    rows = "\n".join(
        '        <paletteEntry value="%d" color="%s" label="%s" '
        'alpha="255"/>' % (v, c, escape(lab, quote=True))
        for v, c, lab in entries)
    qml = """<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.28" styleCategories="AllStyleCategories">
  <pipe>
    <rasterrenderer type="paletted" band="1" opacity="1" alphaBand="-1"
                    nodataColor="">
      <colorPalette>
%s
      </colorPalette>
    </rasterrenderer>
  </pipe>
</qgis>
""" % rows
    path = os.path.splitext(raster_path)[0] + ".qml"
    with open(path, "w", encoding="utf-8") as f:
        f.write(qml)
    return path


def write_ramp_qml(raster_path, vmin, vmax, colours=("#a6611a", "#f5f5f5",
                                                      "#018571")):
    """Sidecar .qml with a three-colour ramp between vmin and vmax."""
    mid = (vmin + vmax) / 2.0
    qml = """<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.28" styleCategories="AllStyleCategories">
  <pipe>
    <rasterrenderer type="singlebandpseudocolor" band="1" opacity="1"
                    alphaBand="-1" classificationMin="%(a)g"
                    classificationMax="%(b)g">
      <rastershader>
        <colorrampshader colorRampType="INTERPOLATED" classificationMode="1"
                         clip="0" minimumValue="%(a)g" maximumValue="%(b)g">
          <item value="%(a)g" color="%(c0)s" label="%(a)g" alpha="255"/>
          <item value="%(m)g" color="%(c1)s" label="%(m)g" alpha="255"/>
          <item value="%(b)g" color="%(c2)s" label="%(b)g" alpha="255"/>
        </colorrampshader>
      </rastershader>
    </rasterrenderer>
  </pipe>
</qgis>
""" % {"a": vmin, "b": vmax, "m": mid, "c0": colours[0], "c1": colours[1],
       "c2": colours[2]}
    path = os.path.splitext(raster_path)[0] + ".qml"
    with open(path, "w", encoding="utf-8") as f:
        f.write(qml)
    return path


def nan_to_nodata(a):
    a = a.astype(np.float32).copy()
    a[~np.isfinite(a)] = NODATA
    return a

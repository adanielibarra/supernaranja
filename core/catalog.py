"""Catalogue of the author's QGIS plugins, grouped by theme, for the
"Other ideas" section of the credits. The same file is shared by all the
plugins: edit it in one place and copy it to the others."""

import html

PAGE = "https://plugins.qgis.org/plugins/"
USER_PAGE = "https://plugins.qgis.org/plugins/user/adanielibarra/"

# (title ES, title EN, [(name, slug in plugins.qgis.org), ...]); names in
# alphabetical order inside each group
GROUPS = [
    ("VEGETACIÓN Y CULTIVOS", "VEGETATION AND CROPS", [
        ("CitriSat", "citrisat"),
        ("CLAUDIA", "claudia"),
        ("EloteSat Tamaulipas", "elotesat"),
        ("SuperNaranja y SuperLimón", "supernaranja"),
    ]),
    ("COSTAS Y MAR", "COASTS AND SEA", [
        ("Coastal Inundation Under Climate Change",
         "CoastalInundation_Under_ClimateChange"),
        ("FIC Coastal Change Analysis", "FIC_Coastal_Change_Analysis"),
        ("GLUB", "glub"),
        ("StarShoal", "starshoal"),
    ]),
    ("CARTOGRAFÍA Y UTILIDADES", "MAPPING AND TOOLS", [
        ("DEM-o-gorgon", "dem_o_gorgon"),
        ("GIS in Style", "gis_in_style"),
        ("Parcel-o-rama", "parcelorama"),
        ("VaquerosGIS", "VaquerosGIS"),
    ]),
]


def html_block(lang, group_class="role", name_class="film"):
    """HTML paragraphs: one small title per group, then one linked name
    per plugin."""
    e = html.escape
    out = []
    for title_es, title_en, plugins in GROUPS:
        out.append('<p class="%s">%s</p>'
                   % (group_class, e(title_es if lang == "es" else title_en)))
        for name, slug in plugins:
            out.append('<p class="%s"><a href="%s%s/">%s</a></p>'
                       % (name_class, PAGE, slug, e(name)))
        out.append("<p>&nbsp;</p>")
    return "\n".join(out)

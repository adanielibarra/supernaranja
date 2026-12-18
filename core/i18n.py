"""Minimal ES/EN translation table (no Qt Linguist), as in CitriSat.

tr(key, *args) returns the text in the current language, formatted with
args. Unknown keys are returned as they are, so a missing entry is visible
but never breaks the plugin.
"""

LANGS = {"es": "Español", "en": "English"}
_lang = "es"


def set_lang(code):
    global _lang
    _lang = code if code in LANGS else "en"


def lang():
    return _lang


def tr(key, *args):
    entry = STRINGS.get(key)
    text = key if entry is None else entry[0 if _lang == "es" else 1]
    return text % args if args else text


def num(v, nd=1):
    """Number with the decimal mark of the language (comma in Spanish)
    and a thin thousands separator."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    txt = "{:,.{}f}".format(v, nd)
    if _lang == "es":
        txt = txt.replace(",", "\u2009").replace(".", ",")
    else:
        txt = txt.replace(",", "\u2009")
    return txt


def default_lang():
    """Saved choice, else the QGIS interface language, else English."""
    try:
        from qgis.core import QgsSettings
        s = QgsSettings()
        saved = s.value("SuperNaranja/lang", "")
        if saved in LANGS:
            return saved
        loc = s.value("locale/userLocale", "") or ""
        if not loc:
            from qgis.PyQt.QtCore import QLocale
            loc = QLocale().name()
        return "es" if str(loc).lower().startswith("es") else "en"
    except Exception:
        return "en"


def save_lang(code):
    from qgis.core import QgsSettings
    QgsSettings().setValue("SuperNaranja/lang", code)


# key: (español, english)
STRINGS = {
    # ---- window and tabs
    "win.title": ("CLAUDIA", "CLAUDIA"),
    "tab.home": ("Inicio", "Home"),
    "tab.images": ("1 · Imágenes", "1 · Images"),
    "tab.evergreen": ("2 · Perennes", "2 · Evergreen"),
    "tab.deciduous": ("3 · Caducifolios", "3 · Deciduous"),
    "tab.credits": ("Créditos", "Credits"),
    "tab.report": ("4 · Informe", "4 · Report"),
    "rt.sec.data": ("Datos", "Data"),
    "rt.sec.data.hint": (
        "Usa lo calculado en la carpeta de trabajo: el último mapa de "
        "perennes y el último mapa de arbolado.",
        "Uses what was computed in the working folder: the latest evergreen "
        "map and the latest tree cover map."),
    "rt.title": ("Título del informe", "Report title"),
    "rt.groups": ("Superficies por grupo (opcional)",
                  "Areas per group (optional)"),
    "rt.layer": ("Capa de polígonos", "Polygon layer"),
    "rt.field": ("Campo para agrupar", "Field to group by"),
    "rt.groups.hint": (
        "Por ejemplo municipios o parcelas: se calcula la superficie de cada "
        "clase dentro de cada valor del campo.",
        "For example municipalities or plots: the area of each class is "
        "computed inside each value of the field."),
    "rt.sec.out": ("Salida", "Output"),
    "rt.sec.out.hint": (
        "Todo se guarda en la subcarpeta informe/ de la carpeta de trabajo.",
        "Everything is saved in the informe/ subfolder of the working "
        "folder."),
    "rt.lang": ("Idioma del informe", "Report language"),
    "rt.formats": ("Formatos", "Formats"),
    "rt.osm": ("Fondo de OpenStreetMap en los mapas",
               "OpenStreetMap background in the maps"),
    "rt.osm.tip": ("Necesita internet. Sin él, los mapas salen sin fondo.",
                   "Needs internet. Without it the maps have no "
                   "background."),
    "rt.open": ("Abrir el PDF al terminar", "Open the PDF when finished"),
    "rt.run": ("Generar informe", "Generate report"),
    "rt.gather": ("Leyendo los resultados...", "Reading the results..."),
    "rt.pdf": ("Componiendo el PDF (mapas y gráficos)...",
               "Building the PDF (maps and charts)..."),
    "rt.done": ("Guardado: %s", "Saved: %s"),
    "rt.err.noformat": ("Marca al menos un formato.",
                        "Check at least one format."),
    "home.language": ("Idioma", "Language"),
    "home.subtitle": ("Arbolado perenne y caducifolio con Sentinel",
                      "Evergreen and deciduous tree cover with Sentinel"),
    "home.version": ("Versión %s", "Version %s"),
    "ui.required": ("dato obligatorio", "required"),
    "cancel": ("Cancelar", "Cancel"),
    "cancelled": ("Cancelado.", "Cancelled."),
    "win.seca": ("Secas", "Dry season"),
    "win.lluvias": ("Lluvias", "Rains"),

    # ---- sources (from CitriSat)
    "coll.c1": ("Earth Search, Sentinel-2 L2A colección 1 (recomendada)",
                "Earth Search, Sentinel-2 L2A collection 1 (recommended)"),
    "coll.old": ("Earth Search, Sentinel-2 L2A (antigua)",
                 "Earth Search, Sentinel-2 L2A (old)"),
    "coll.cdse": ("Copernicus Data Space (claves S3)",
                  "Copernicus Data Space (S3 keys)"),
    "stac.net": ("Error de red en el catálogo: %s",
                 "Network error in the catalogue: %s"),
    "stac.json": ("Respuesta del catálogo no válida: %s",
                  "Invalid catalogue response: %s"),
    "stac.fail": ("Falló la búsqueda en el catálogo: %s",
                  "Catalogue search failed: %s"),
    "stac.unexpected": ("Respuesta inesperada del catálogo: %s",
                        "Unexpected catalogue response: %s"),
    "net.proxy": ("proxy %s", "proxy %s"),
    "net.noproxy": ("sin proxy", "no proxy"),
    "net.cdse": ("CDSE, claves %s", "CDSE, keys %s"),
    "net.nokeys": ("sin claves", "no keys"),

    # ---- tab 1
    "im.sec.area": ("Zona", "Area"),
    "im.sec.area.hint": (
        "Capa de polígonos con la zona de trabajo. Todo se calcula en una "
        "malla de 10 m en la zona UTM del centro de la zona.",
        "Polygon layer with the study area. Everything is computed on a "
        "10 m grid in the UTM zone of the centre of the area."),
    "im.aoi": ("Zona de trabajo", "Study area"),
    "im.layer": ("Capa de polígonos", "Polygon layer"),
    "im.selected": ("Solo entidades seleccionadas",
                    "Selected features only"),
    "im.area": ("%.0f km² · EPSG:%d · %d × %d píxeles de 10 m",
                "%.0f km² · EPSG:%d · %d × %d pixels of 10 m"),
    "im.sec.win": ("Ventanas y fuente", "Windows and source"),
    "im.sec.win.hint": (
        "Dos ventanas: final de secas (los caducifolios y el pasto, parados) "
        "y final de lluvias (todo verde). Las de fábrica son para "
        "Tamaulipas.",
        "Two windows: end of the dry season (deciduous trees and grass "
        "dormant) and end of the rains (everything green). The defaults "
        "are for Tamaulipas."),
    "im.windows": ("Ventanas", "Windows"),
    "im.year": ("Año", "Year"),
    "im.to": ("a", "to"),
    "im.tamps": ("Ventanas de Tamaulipas para este año",
                 "Tamaulipas windows for this year"),
    "im.tamps.tip": (
        "Secas: 15 de marzo a 15 de mayo. Lluvias: 25 de septiembre a 10 de "
        "noviembre. Propuesta a revisar con conocimiento de la zona.",
        "Dry: 15 March to 15 May. Rains: 25 September to 10 November. A "
        "proposal to check against local knowledge."),
    "im.source.group": ("Fuente y nubes", "Source and clouds"),
    "im.source": ("Fuente", "Source"),
    "im.cdse": ("Claves S3 de CDSE", "CDSE S3 keys"),
    "im.cdse.key": ("access key", "access key"),
    "im.cdse.secret": ("secret key", "secret key"),
    "im.cdse.link": ('<a href="%s">Crear claves</a>',
                     '<a href="%s">Create keys</a>'),
    "im.cloud": ("Nubes máx. en la tesela", "Max. cloud in tile"),
    "im.cloud.tip": (
        "Filtro grueso del catálogo: nubosidad de la tesela entera.",
        "Coarse catalogue filter: cloud cover of the whole tile."),
    "im.clear": ("Mínimo despejado en la zona", "Minimum clear in the area"),
    "im.clear.tip": (
        "Se descarta la pasada si dentro de la zona hay menos cielo "
        "despejado que esto (SCL 4, 5, 6, 7). Los píxeles nublados de las "
        "pasadas que se quedan se quitan uno a uno.",
        "A pass is skipped if the area has less clear sky than this (SCL "
        "4, 5, 6, 7). Cloudy pixels of the passes that stay are removed one "
        "by one."),
    "im.sec.out": ("Índices y salida", "Indices and output"),
    "im.sec.out.hint": (
        "Para perennes hace falta al menos un índice de verdor (OSAVI, "
        "MSAVI2, EVI2, EVI, SAVI o NDVI). NDMI y BSI son filtros "
        "opcionales; NIR hace falta para las coníferas.",
        "Evergreen mapping needs at least one greenness index (OSAVI, "
        "MSAVI2, EVI2, EVI, SAVI or NDVI). NDMI and BSI are optional "
        "filters; NIR is needed for conifers."),
    "im.indices": ("Índices", "Indices"),
    "im.output": ("Salida", "Output"),
    "im.outdir": ("Carpeta de trabajo", "Working folder"),
    "im.addmap": ("Añadir los compuestos al mapa",
                  "Add the composites to the map"),
    "im.then": ("Al terminar, calcular perennes (pestaña 2)",
                "When finished, run evergreen (tab 2)"),
    "im.run": ("Descargar y componer", "Download and composite"),
    "im.big": ("La zona tiene %.0f km². Se procesa por bloques, así que "
               "la memoria no es problema, pero cada pasada ocupa unos "
               "%.1f GB en disco y la descarga puede tardar horas. ¿Seguir?",
               "The area is %.0f km². It is processed in blocks, so memory "
               "is not a problem, but each pass takes about %.1f GB of disk "
               "and the download can take hours. Continue?"),
    "im.start": ("Zona %.0f km², EPSG:%d; %s",
                 "Area %.0f km², EPSG:%d; %s"),
    "im.done": ("Listo: %d compuestos en %s", "Done: %d composites in %s"),

    # ---- indices
    "ix.osavi": ("OSAVI: verdor corrigiendo el brillo del suelo (10 m)",
                 "OSAVI: greenness corrected for soil brightness (10 m)"),
    "ix.msavi2": ("MSAVI2: como SAVI, con el factor de suelo automático "
                  "(10 m)", "MSAVI2: like SAVI, with automatic soil factor "
                  "(10 m)"),
    "ix.evi2": ("EVI2: EVI sin banda azul, satura menos (10 m)",
                "EVI2: EVI without the blue band, saturates less (10 m)"),
    "ix.evi": ("EVI: usa la banda azul, sensible a la atmósfera (10 m)",
               "EVI: uses the blue band, sensitive to the atmosphere "
               "(10 m)"),
    "ix.savi": ("SAVI con L = 0,5 (10 m)", "SAVI with L = 0.5 (10 m)"),
    "ix.ndvi": ("NDVI, de referencia (10 m)", "NDVI, for reference (10 m)"),
    "ix.ndmi": ("NDMI: agua en la copa (B8A y B11, 20 m)",
                "NDMI: canopy water (B8A and B11, 20 m)"),
    "ix.bsi": ("BSI: suelo desnudo (B11 a 20 m)",
               "BSI: bare soil (B11 at 20 m)"),

    # ---- pipeline log
    "s2.clear": ("  %s: %.0f %% despejado en la zona",
                 "  %s: %.0f %% clear in the area"),
    "s2.cloudy": ("despejado %.0f %% < mínimo %.0f %%",
                  "clear %.0f %% < minimum %.0f %%"),
    "s2.nooffset": ("línea de proceso desconocida, no se sabe el offset",
                    "unknown processing baseline, offset unknown"),
    "s2.reused": ("ya descargada", "already downloaded"),
    "cp.nofiles": ("No hay ninguna pasada válida en la ventana de %s. Amplía "
                   "las fechas o baja el mínimo despejado.",
                   "No valid pass in the %s window. Widen the dates or "
                   "lower the minimum clear."),
    "cp.block": ("  compuesto %s: %d %%", "  composite %s: %d %%"),
    "pl.othergrid": ("La carpeta %s ya tiene datos de otra zona. Usa otra "
                     "carpeta.", "Folder %s already holds data of another "
                     "area. Use another folder."),
    "pl.emptymask": ("La zona no cubre ningún píxel.",
                     "The area does not cover any pixel."),
    "pl.search": ("Buscando %s: %s a %s", "Searching %s: %s to %s"),
    "pl.found": ("  %d pasadas", "  %d passes"),
    "pl.skipped": ("%s descartada: %s", "%s skipped: %s"),
    "pl.error": ("%s con error: %s", "%s failed: %s"),
    "pl.composite": ("Compuesto de %s con %d pasadas",
                     "Composite of %s from %d passes"),
    "pl.nocomp": ("Falta el compuesto %s de %s. Calcúlalo en la pestaña 1.",
                  "Composite %s of %s is missing. Compute it in tab 1."),
    "pl.nogrid": ("La carpeta %s no tiene datos de la pestaña 1.",
                  "Folder %s has no data from tab 1."),
    "pl.area": ("  %s: %.1f ha", "  %s: %.1f ha"),
    "pl.nowoody": ("Sin radar ni altura no se puede separar árbol de pasto: "
                   "todo lo estacional queda como 'sin confirmar'.",
                   "Without radar or height trees cannot be told from "
                   "grass: everything seasonal stays 'not confirmed'."),
    "s1.search": ("Buscando Sentinel-1 RTC: %s a %s",
                  "Searching Sentinel-1 RTC: %s to %s"),
    "s1.found": ("  %d escenas con VH", "  %d scenes with VH"),
    "s1.nokey": ("Falta la clave de Planetary Computer.",
                 "The Planetary Computer key is missing."),
    "s1.token.fail": ("No se pudo obtener el permiso de lectura de "
                      "Planetary Computer (¿clave válida?): %s",
                      "Could not get the Planetary Computer read token "
                      "(valid key?): %s"),
    "s1.noscenes": ("No hay escenas Sentinel-1 en esas fechas.",
                    "No Sentinel-1 scenes in those dates."),
    "chm.fetch": ("Leyendo la altura de dosel (WRI/Meta)...",
                  "Reading canopy height (WRI/Meta)..."),

    # ---- classes
    "cl.other": ("Otro", "Other"),
    "cl.evergreen": ("Perenne", "Evergreen"),
    "cl.seasonal": ("Estacional sin confirmar (árbol, pasto o cultivo)",
                    "Seasonal, not confirmed (tree, grass or crop)"),
    "cl.deciduous": ("Caducifolio leñoso candidato",
                     "Deciduous woody candidate"),
    "cl.noheight": (" (sin dato de altura)", " (no height data)"),
    "cl.ev.tall": ("Perenne alto (≥ %g m: sobre todo bosque)",
                   "Evergreen tall (≥ %g m: mostly forest)"),
    "cl.ev.low": ("Perenne bajo (< %g m: cultivo arbóreo, matorral o bosque "
                  "bajo)", "Evergreen low (< %g m: orchard, scrub or low "
                  "forest)"),
    "cl.de.tall": ("Caducifolio alto (≥ %g m: sobre todo bosque)",
                   "Deciduous tall (≥ %g m: mostly forest)"),
    "cl.de.low": ("Caducifolio bajo (< %g m: matorral, selva baja o "
                  "frutal)", "Deciduous low (< %g m: scrub, low forest or "
                  "orchard)"),

    # ---- modes and thresholds
    "mode": ("Umbrales", "Thresholds"),
    "mode.otsu": ("Automáticos (Otsu)", "Automatic (Otsu)"),
    "mode.manual": ("Manuales", "Manual"),
    "mode.metrics": ("Solo métricas, sin clasificar",
                     "Metrics only, no classes"),
    "mode.tip": (
        "Otsu calcula un umbral por variable a partir del histograma de tu "
        "zona; supone que hay dos grupos.",
        "Otsu computes one threshold per variable from the histogram of "
        "your area; it assumes two groups."),
    "thr.note": (
        "Los valores de fábrica son un punto de partida, no están "
        "calibrados. Con datos de campo, ajústalos.",
        "The default values are a starting point, not calibrated. Adjust "
        "them with field data."),
    "thr.used": ("Umbral %s = %.3f", "Threshold %s = %.3f"),
    "done.files": ("Listo: %d rásters (%d añadidos al mapa).",
                   "Done: %d rasters (%d added to the map)."),

    # ---- tab 2
    "ev.sec.data": ("Datos", "Data"),
    "ev.sec.data.hint": ("La carpeta de trabajo de la pestaña 1.",
                         "The working folder of tab 1."),
    "ev.folder": ("Carpeta de trabajo", "Working folder"),
    "ev.index": ("Índice de verdor", "Greenness index"),
    "ev.index.hint": (
        "OSAVI es la opción por defecto: corrige el suelo sin parámetros. "
        "El índice tiene que estar calculado en la pestaña 1.",
        "OSAVI is the default: it corrects for soil with no parameters. "
        "The index must have been computed in tab 1."),
    "ev.sec.rule": ("Regla", "Rule"),
    "ev.sec.rule.hint": (
        "Perenne: verdor alto en secas y en lluvias.",
        "Evergreen: high greenness in the dry season and in the rains."),
    "ev.green": ("Verdor mínimo en las dos ventanas",
                 "Minimum greenness in both windows"),
    "ev.green.tip": ("Con Otsu se calcula sobre el menor de los dos valores.",
                     "With Otsu it is computed on the lower of the two "
                     "values."),
    "ev.ndmi": ("Exigir NDMI de secas ≥", "Require dry-season NDMI ≥"),
    "ev.ndmi.tip": (
        "Agua en la copa en plena sequía: separa lo regado o de raíz "
        "profunda del matorral seco.",
        "Canopy water at the peak of the drought: separates irrigated or "
        "deep-rooted trees from dry shrubs."),
    "ev.bsi": ("Quitar suelo desnudo: BSI de secas ≥",
               "Remove bare soil: dry-season BSI ≥"),
    "ev.bsi.tip": ("Usa el valor escrito también en modo Otsu.",
                   "Uses the typed value in Otsu mode too."),
    "ev.run": ("Calcular perennes", "Compute evergreen"),

    # ---- tab 3
    "de.sec.data": ("Datos", "Data"),
    "de.sec.data.hint": ("La carpeta de trabajo de la pestaña 1.",
                         "The working folder of tab 1."),
    "de.uses.ev": (
        "Usa el índice de verdor y la regla de perennes de la pestaña 2 "
        "para no contar lo perenne como caducifolio.",
        "Uses the greenness index and evergreen rule of tab 2 so evergreen "
        "trees are not counted as deciduous."),
    "de.see.ev": ("Revisa la pestaña 2.", "Check tab 2."),
    "de.sec.s1": ("Radar Sentinel-1", "Sentinel-1 radar"),
    "de.sec.s1.hint": (
        "VH en secas: las ramas devuelven más señal que el pasto seco.",
        "VH in the dry season: branches return more signal than dry "
        "grass."),
    "de.s1.use": ("Usar Sentinel-1 VH (Planetary Computer, RTC)",
                  "Use Sentinel-1 VH (Planetary Computer, RTC)"),
    "de.pc": ("Clave de Planetary Computer", "Planetary Computer key"),
    "de.pc.key": ("clave de suscripción", "subscription key"),
    "de.pc.link": ('<a href="%s">Planetary Computer</a>',
                   '<a href="%s">Planetary Computer</a>'),
    "de.pc.save": ("Recordar la clave en este ordenador",
                   "Remember the key on this computer"),
    "de.pc.save.tip": ("Se guarda sin cifrar en la configuración de QGIS.",
                       "It is stored unencrypted in the QGIS settings."),
    "de.orbit": ("Órbita", "Orbit"),
    "orbit.both": ("Las dos", "Both"),
    "orbit.descending": ("Descendente", "Descending"),
    "orbit.ascending": ("Ascendente", "Ascending"),
    "de.s1.dates": ("Fechas del radar", "Radar dates"),
    "de.vh": ("VH mínimo en secas", "Minimum dry-season VH"),
    "de.vh.tip": (
        "Valor de partida sin calibrar. Pasto seco y suelo suelen estar "
        "más bajos que el matorral y la selva.",
        "Uncalibrated starting value. Dry grass and soil are usually lower "
        "than shrubland and forest."),
    "de.s1.note": (
        "Las fechas siguen a la ventana de secas de la pestaña 1. La "
        "colección RTC necesita una cuenta de Planetary Computer.",
        "The dates follow the dry window of tab 1. The RTC collection "
        "needs a Planetary Computer account."),
    "de.sec.h": ("Altura de dosel", "Canopy height"),
    "de.sec.h.hint": ("Mapa global de WRI y Meta, 1 m, bucket público.",
                      "Global WRI and Meta map, 1 m, public bucket."),
    "de.h.use": ("Usar la altura de dosel WRI/Meta",
                 "Use WRI/Meta canopy height"),
    "de.h.min": ("Altura mínima (media del píxel)",
                 "Minimum height (pixel mean)"),
    "de.h.tip": (
        "Media de los píxeles de 1 m dentro de cada píxel de 10 m. Un árbol "
        "suelto con suelo alrededor da una media baja.",
        "Mean of the 1 m pixels inside each 10 m pixel. A single tree with "
        "soil around gives a low mean."),
    "de.h.split": ("Separar alto / bajo con umbral",
                   "Split tall / low at"),
    "de.h.split.tip": (
        "Bajo no quiere decir cultivo: el matorral y la selva baja también "
        "son bajos, y un frutal viejo puede ser alto. 6 m es una suposición "
        "sin calibrar.",
        "Low does not mean orchard: scrub and low forest are low too, and "
        "an old orchard can be tall. 6 m is an uncalibrated guess."),
    "de.h.note": (
        "Es una sola foto hecha con imágenes de varios años (sobre todo "
        "2018 a 2020) y su error medio declarado ronda los 2,8 m.",
        "It is a single snapshot from imagery of several years (mostly "
        "2018 to 2020) with a stated mean error around 2.8 m."),
    "de.sec.rule": ("Regla", "Rule"),
    "de.sec.rule.hint": (
        "Estacional: verde en lluvias, bastante más que en secas, y no "
        "perenne.",
        "Seasonal: green in the rains, clearly more than in the dry "
        "season, and not evergreen."),
    "de.wet": ("Verdor mínimo en lluvias", "Minimum greenness in the rains"),
    "de.wet.tip": ("Mismo índice que la pestaña 2.", "Same index as tab 2."),
    "de.diff": ("Subida mínima de secas a lluvias",
                "Minimum rise from dry to rains"),
    "de.diff.tip": ("Verdor de lluvias menos verdor de secas.",
                    "Greenness in the rains minus greenness in the dry "
                    "season."),
    "de.run": ("Calcular caducifolios", "Compute deciduous"),


    # ---- conifers, dubious pixels, DEM
    "ix.nir": ("NIR: reflectancia B08, para separar coníferas (10 m)",
               "NIR: B08 reflectance, to tell conifers apart (10 m)"),
    "ev.obs": ("Mínimo de fechas despejadas", "Minimum clear dates"),
    "ev.obs.tip": (
        "Los píxeles con menos fechas despejadas que esto en alguna ventana "
        "salen como 'dudoso'. 0 lo desactiva.",
        "Pixels with fewer clear dates than this in either window come out "
        "as 'dubious'. 0 turns it off."),
    "ev.sec.con": ("Coníferas", "Conifers"),
    "ev.sec.con.hint": (
        "Dentro de lo perenne, las coníferas reflejan menos en el infrarrojo "
        "cercano (NIR) que las frondosas.",
        "Within the evergreen pixels, conifers reflect less near infrared "
        "(NIR) than broadleaf trees."),
    "ev.con.use": ("Separar coníferas candidatas",
                   "Split off candidate conifers"),
    "ev.nir": ("NIR de secas por debajo de", "Dry-season NIR below"),
    "ev.nir.tip": (
        "Reflectancia B08. Valor de partida sin calibrar. Con Otsu se calcula "
        "solo entre los píxeles perennes.",
        "B08 reflectance. Uncalibrated starting value. With Otsu it is "
        "computed only among the evergreen pixels."),
    "ev.dem": ("Exigir altitud mínima (Copernicus DEM 30 m)",
               "Require minimum elevation (Copernicus DEM 30 m)"),
    "ev.dem.tip": (
        "En Tamaulipas los pinares están sobre todo en la Sierra Madre y el "
        "altiplano. 800 m es una suposición; ajústala.",
        "In Tamaulipas pine forests are mostly in the Sierra Madre and the "
        "plateau. 800 m is a guess; adjust it."),
    "ev.shade": ("Marcar las coníferas en umbría como dudosas",
                 "Flag conifers on shaded slopes as doubtful"),
    "ev.shade.tip": (
        "Una ladera en sombra oscurece el NIR y puede parecer pinar. Se "
        "calcula con la pendiente y orientación del DEM y el sol hacia las "
        "10:30 en mitad de la ventana de secas.",
        "A shaded slope darkens the NIR and can look like a pine forest. "
        "Computed from the DEM slope and aspect and the sun at about 10:30 "
        "in the middle of the dry window."),
    "ev.con.note": (
        "Es la regla más floja del plugin: sin datos de campo, lo que sale "
        "es 'conífera candidata'. Necesita el compuesto NIR de la pestaña 1.",
        "This is the weakest rule of the plugin: without field data the "
        "result is 'candidate conifer'. Needs the NIR composite of tab 1."),
    "cl.broadleaf": ("Perenne de hoja ancha", "Evergreen broadleaf"),
    "cl.conifer": ("Conífera candidata", "Candidate conifer"),
    "cl.conifer.shade": ("Conífera dudosa (umbría)",
                         "Doubtful conifer (shaded slope)"),
    "cl.dubious": ("Dudoso: menos de %d fechas despejadas",
                   "Dubious: fewer than %d clear dates"),
    "dem.fetch": ("Leyendo el DEM de Copernicus...",
                  "Reading the Copernicus DEM..."),
    "dem.sun": ("  sol para la umbría: cenit %.0f°, azimut %.0f°",
                "  sun for the shade flag: zenith %.0f°, azimuth %.0f°"),

    # ---- connection test
    "ct.button": ("Probar conexión", "Test connection"),
    "ct.button.tip": (
        "Comprueba Sentinel-2, Planetary Computer, la altura de Meta y el "
        "DEM con lecturas pequeñas.",
        "Checks Sentinel-2, Planetary Computer, the Meta height map and the "
        "DEM with small reads."),
    "ct.start": ("Probando conexión (%s)...", "Testing connection (%s)..."),
    "ct.s2.ok": ("Sentinel-2: catálogo y lectura bien (%s, %.1f s)",
                 "Sentinel-2: catalogue and read fine (%s, %.1f s)"),
    "ct.s2.none": ("Sentinel-2: el catálogo responde pero no hay escenas en "
                   "los últimos 60 días",
                   "Sentinel-2: the catalogue answers but has no scenes in "
                   "the last 60 days"),
    "ct.s2.fail": ("Sentinel-2: %s", "Sentinel-2: %s"),
    "ct.s1.ok": ("Planetary Computer: catálogo, permiso y lectura bien "
                 "(%.1f s)", "Planetary Computer: catalogue, token and read "
                 "fine (%.1f s)"),
    "ct.s1.nokey": ("Planetary Computer: catálogo bien (%d escena); sin clave "
                    "en la pestaña 3 no se prueba la lectura",
                    "Planetary Computer: catalogue fine (%d scene); without "
                    "a key in tab 3 the read is not tested"),
    "ct.s1.none": ("Planetary Computer: no hay escenas Sentinel-1 en los "
                   "últimos 60 días", "Planetary Computer: no Sentinel-1 "
                   "scenes in the last 60 days"),
    "ct.s1.fail": ("Planetary Computer: %s", "Planetary Computer: %s"),
    "ct.chm.ok": ("Altura de dosel (Meta): tesela %s accesible (%.1f s)",
                  "Canopy height (Meta): tile %s reachable (%.1f s)"),
    "ct.chm.fail": ("Altura de dosel (Meta): %s", "Canopy height (Meta): %s"),
    "ct.dem.ok": ("DEM Copernicus: tesela %s accesible (%.1f s)",
                  "Copernicus DEM: tile %s reachable (%.1f s)"),
    "ct.dem.fail": ("DEM Copernicus: %s", "Copernicus DEM: %s"),
    "ct.hint.keys": (" (¿clave o permiso?)", " (key or permission?)"),
    "ct.hint.proxy": (" (¿proxy o red? Revisa Configuración > Opciones > Red "
                      "en QGIS)", " (proxy or network? Check Settings > "
                      "Options > Network in QGIS)"),
    "ct.good": ("Conexión correcta con todas las fuentes.",
                "Connection fine with every source."),
    "ct.bad": ("Alguna fuente falla: mira los mensajes de arriba.",
               "Some source fails: see the messages above."),


    # ---- report
    "rp.title": ("Informe de arbolado", "Tree cover report"),
    "rp.date": ("Fecha: %s", "Date: %s"),
    "rp.version": ("CLAUDIA %s", "CLAUDIA %s"),
    "rp.toc": ("Índice", "Contents"),
    "rp.s.summary": ("Resumen", "Summary"),
    "rp.s.area": ("Zona de trabajo", "Study area"),
    "rp.s.data": ("Datos usados", "Data used"),
    "rp.s.method": ("Método", "Method"),
    "rp.s.results": ("Resultados", "Results"),
    "rp.s.quality": ("Calidad de los datos", "Data quality"),
    "rp.s.limits": ("Limitaciones", "Limitations"),
    "rp.s.cite": ("Cómo citar y créditos", "How to cite and credits"),
    "rp.s.annex": ("Anexos", "Annexes"),
    "rp.sum.intro": (
        "Zona de %s km². Ventana de secas: %s. Ventana de lluvias: %s. "
        "Superficie de cada clase en el mapa más completo calculado:",
        "Area of %s km². Dry window: %s. Rain window: %s. Area of each "
        "class in the most complete map computed:"),
    "rp.col.class": ("Clase", "Class"),
    "rp.col.item": ("Concepto", "Item"),
    "rp.col.value": ("Valor", "Value"),
    "rp.col.step": ("Paso", "Step"),
    "rp.col.var": ("Variable", "Variable"),
    "rp.col.mode": ("Modo", "Mode"),
    "rp.col.group": ("Grupo", "Group"),
    "rp.col.total": ("Total (ha)", "Total (ha)"),
    "rp.col.date": ("Fecha", "Date"),
    "rp.col.sat": ("Satélite", "Satellite"),
    "rp.col.clear": ("Despejado en la zona (%)", "Clear in the area (%)"),
    "rp.col.status": ("Estado", "Status"),
    "rp.col.scene": ("Escena", "Scene"),
    "rp.area.ha": ("Superficie de la zona (ha)", "Area (ha)"),
    "rp.area.crs": ("Sistema de referencia de la malla", "Grid CRS"),
    "rp.area.grid": ("Malla (columnas × filas)", "Grid (columns × rows)"),
    "rp.area.bbox": ("Extensión (lon/lat)", "Extent (lon/lat)"),
    "rp.d.s2": ("Sentinel-2 L2A", "Sentinel-2 L2A"),
    "rp.d.win": ("%s (%s): %d pasadas encontradas, %d usadas.",
                 "%s (%s): %d passes found, %d used."),
    "rp.d.s2.src": (
        "Colección %s. Filtro de nubes en la tesela: %s %%. Mínimo "
        "despejado dentro de la zona: %s %%. La lista completa está en el "
        "anexo.",
        "Collection %s. Tile cloud filter: %s %%. Minimum clear inside "
        "the area: %s %%. The full list is in the annex."),
    "rp.d.s1": ("Sentinel-1 RTC (Planetary Computer)",
                "Sentinel-1 RTC (Planetary Computer)"),
    "rp.d.s1.txt": ("%d escenas, órbita: %s, fechas: %s.",
                    "%d scenes, orbit: %s, dates: %s."),
    "rp.d.aux": ("Altura de dosel y DEM", "Canopy height and DEM"),
    "rp.d.chm": ("Altura de dosel WRI/Meta v1, teselas: %s.",
                 "WRI/Meta canopy height v1, tiles: %s."),
    "rp.d.dem": ("Copernicus DEM GLO-30, teselas: %s.",
                 "Copernicus DEM GLO-30, tiles: %s."),
    "rp.m.ix": ("Índices y compuestos", "Indices and composites"),
    "rp.m.ix.txt": (
        "Índices calculados: %s. En cada ventana se calcula cada índice en "
        "cada pasada sobre los píxeles despejados (SCL 4 y 5), y el compuesto "
        "es la mediana por píxel. Todo está en una malla común de 10 m; las "
        "bandas de 20 m (B8A, B11) se pasan a 10 m con interpolación "
        "bilineal.",
        "Indices computed: %s. In each window every index is computed on "
        "each pass over the clear pixels (SCL 4 and 5), and the composite is "
        "the per-pixel median. Everything is on a common 10 m grid; the 20 m "
        "bands (B8A, B11) are brought to 10 m with bilinear "
        "interpolation."),
    "rp.m.rules": ("Reglas", "Rules"),
    "rp.m.r.ev": (
        "Perenne: verdor por encima del umbral en secas y en lluvias; "
        "opcionalmente NDMI de secas por encima de su umbral y BSI de secas "
        "por debajo del suyo.",
        "Evergreen: greenness above the threshold in both windows; "
        "optionally dry-season NDMI above its threshold and dry-season BSI "
        "below its own."),
    "rp.m.r.con": (
        "Conífera candidata: perenne con NIR de secas por debajo del umbral "
        "y, si se pidió, por encima de una altitud mínima. Las que caen en "
        "ladera en sombra (iluminación relativa < 0,75) salen como dudosas.",
        "Candidate conifer: evergreen with dry-season NIR below the "
        "threshold and, if requested, above a minimum elevation. Those on a "
        "shaded slope (relative illumination < 0.75) are doubtful."),
    "rp.m.r.seas": (
        "Estacional: no perenne, verdor de lluvias por encima del umbral y "
        "subida de secas a lluvias por encima de su umbral.",
        "Seasonal: not evergreen, rain-season greenness above the threshold "
        "and rise from dry to rains above its threshold."),
    "rp.m.r.woody": (
        "Caducifolio leñoso candidato: estacional con VH de secas por encima "
        "del umbral (radar) y altura media por encima de la mínima, según "
        "los filtros usados.",
        "Deciduous woody candidate: seasonal with dry-season VH above the "
        "threshold (radar) and mean height above the minimum, depending on "
        "the filters used."),
    "rp.m.r.tall": (
        "Alto / bajo: con la altura media del píxel de 10 m. Bajo no quiere "
        "decir cultivo.",
        "Tall / low: from the mean height of the 10 m pixel. Low does not "
        "mean orchard."),
    "rp.m.r.dub": (
        "Dudoso: píxeles con menos fechas despejadas de las pedidas en "
        "alguna ventana.",
        "Dubious: pixels with fewer clear dates than requested in either "
        "window."),
    "rp.m.thr": ("Umbrales usados", "Thresholds used"),
    "rp.m.nothr": ("Solo se calcularon métricas, sin umbrales.",
                   "Only metrics were computed, no thresholds."),
    "rp.map.ev": ("Perennes", "Evergreen"),
    "rp.map.all": ("Mapa de arbolado", "Tree cover map"),
    "rp.map.nobs": ("Fechas despejadas (secas)", "Clear dates (dry)"),
    "rp.cap.map": ("Fichero: %s.", "File: %s."),
    "rp.legend.below": ("Leyenda: colores de la tabla de abajo. Contorno "
                        "rojo: zona de trabajo.",
                        "Legend: colours in the table below. Red outline: "
                        "study area."),
    "rp.cap.nobs": ("Fechas despejadas por píxel en la ventana de secas: rojo, "
                    "pocas (0); azul, muchas (10 o más).",
                    "Clear dates per pixel in the dry window: red, few (0); "
                    "blue, many (10 or more)."),
    "rp.groups": ("Superficie (ha) de cada clase por grupo:",
                  "Area (ha) of each class per group:"),
    "rp.hists": ("Distribución de las variables y umbrales",
                 "Distribution of the variables and thresholds"),
    "rp.hists.txt": (
        "La línea roja es el umbral usado. Un umbral en medio de un solo "
        "pico separa poco: hay que mirarlo con cuidado.",
        "The red line is the threshold used. A threshold in the middle of a "
        "single peak separates little: read it with care."),
    "hist.green": ("Verdor mínimo de las dos ventanas (%s)",
                   "Lower greenness of the two windows (%s)"),
    "hist.nir": ("NIR de secas en los píxeles perennes (%s)",
                 "Dry-season NIR in the evergreen pixels (%s)"),
    "hist.diff": ("Subida de verdor de secas a lluvias (%s)",
                  "Greenness rise from dry to rains (%s)"),
    "hist.vh": ("VH de secas, dB (%s)", "Dry-season VH, dB (%s)"),
    "hist.h": ("Altura media de dosel (%s)", "Mean canopy height (%s)"),
    "rp.pixels": ("píxeles", "pixels"),
    "rp.thr.x": ("umbral", "threshold"),
    "rp.thr.min": ("mínimo", "minimum"),
    "rp.thr.tall": ("alto", "tall"),
    "rp.osm": ("Fondo © colaboradores de OpenStreetMap",
               "Background © OpenStreetMap contributors"),
    "rp.q.nobs": ("%s: mediana de fechas despejadas por píxel: %s.",
                  "%s: median of clear dates per pixel: %s."),
    "rp.q.dub": ("%s: superficie marcada como dudosa: %s ha (%s %%).",
                 "%s: area flagged as dubious: %s ha (%s %%)."),
    "rp.l.1": ("A 10 m un píxel mezcla copa y suelo; los árboles sueltos se "
               "ven mal.", "At 10 m a pixel mixes canopy and soil; "
               "scattered trees are hard to see."),
    "rp.l.2": ("Los umbrales de partida no están calibrados. Sin datos de "
               "campo no se conoce la exactitud del mapa.",
               "The default thresholds are not calibrated. Without field "
               "data the accuracy of the map is unknown."),
    "rp.l.3": ("Caña de azúcar, sorgo de riego y olivo regado pueden salir "
               "como perennes.", "Sugar cane, irrigated sorghum and "
               "irrigated olive can come out as evergreen."),
    "rp.l.4": ("Con dos fechas, un caducifolio y un pastizal se parecen; sin "
               "radar ni altura, lo estacional queda sin confirmar.",
               "With two dates a deciduous tree and grass look alike; "
               "without radar or height, seasonal stays unconfirmed."),
    "rp.l.5": ("La separación de coníferas es la regla más débil: una umbría "
               "con frondosas puede salir como conífera.",
               "The conifer split is the weakest rule: a shaded slope with "
               "broadleaf trees can come out as conifer."),
    "rp.l.6": ("La altura de dosel es de una sola época (sobre todo 2018 a "
               "2020) y su error medio declarado ronda los 2,8 m.",
               "Canopy height is from a single period (mostly 2018 to 2020) "
               "with a stated mean error around 2.8 m."),
    "rp.l.warn": ("Avisos de este cálculo", "Warnings of this run"),
    "rp.cite": (
        "Ibarra-Marinas, D., Fenollar-Rueda, A., Contreras Mata, S. L., "
        "Nicolás Rodríguez, M. C. y Jaramillo Pérez, J. M. (2026). CLAUDIA "
        "(versión %s) [complemento de QGIS].",
        "Ibarra-Marinas, D., Fenollar-Rueda, A., Contreras Mata, S. L., "
        "Nicolás Rodríguez, M. C. and Jaramillo Pérez, J. M. (2026). "
        "CLAUDIA (version %s) [QGIS plugin]."),
    "rp.credits.data": (
        "Contiene datos modificados de Copernicus Sentinel, servidos por "
        "Earth Search (Element 84) y Microsoft Planetary Computer. Altura "
        "de dosel: Meta y World Resources Institute (2024). DEM: Copernicus "
        "DEM GLO-30.",
        "Contains modified Copernicus Sentinel data, served by Earth Search "
        "(Element 84) and Microsoft Planetary Computer. Canopy height: Meta "
        "and World Resources Institute (2024). DEM: Copernicus DEM "
        "GLO-30."),
    "rp.a.scenes": ("Escenas", "Scenes"),
    "rp.a.params": ("Parámetros de cada paso", "Settings of each step"),
    "rp.a.gloss": ("Glosario", "Glossary"),
    "rp.g.1": ("Compuesto de mediana: valor central de un índice entre "
               "todas las fechas despejadas de una ventana, píxel a píxel.",
               "Median composite: middle value of an index among all the "
               "clear dates of a window, pixel by pixel."),
    "rp.g.2": ("OSAVI: índice de verdor que reduce el efecto del brillo del "
               "suelo.", "OSAVI: greenness index that reduces the effect of "
               "soil brightness."),
    "rp.g.3": ("NDMI: índice de agua en la copa (infrarrojo cercano y "
               "medio).", "NDMI: canopy water index (near and shortwave "
               "infrared)."),
    "rp.g.4": ("NIR: reflectancia en el infrarrojo cercano; las coníferas "
               "suelen dar valores más bajos que las frondosas.",
               "NIR: near-infrared reflectance; conifers usually give lower "
               "values than broadleaf trees."),
    "rp.g.5": ("VH: retrodispersión del radar Sentinel-1 en polarización "
               "cruzada; responde a ramas y troncos.",
               "VH: Sentinel-1 radar backscatter in cross polarisation; it "
               "responds to branches and trunks."),
    "rp.g.6": ("Otsu: método que elige el umbral que mejor separa dos "
               "grupos en un histograma.",
               "Otsu: method that picks the threshold that best separates two "
               "groups in a histogram."),
    "rp.err.write": ("No se pudo escribir %s", "Could not write %s"),

    # ---- errors
    "err.nolayer": ("Elige una capa de polígonos.",
                    "Choose a polygon layer."),
    "err.nogeom": ("La capa (o la selección) no tiene geometrías.",
                   "The layer (or selection) has no geometries."),
    "err.notpoly": ("La zona tiene que ser de polígonos.",
                    "The area must be polygons."),
    "err.dates": ("La fecha inicial es posterior a la final.",
                  "The start date is after the end date."),
    "err.nogreen": ("Marca al menos un índice de verdor.",
                    "Check at least one greenness index."),
    "err.nofolder": ("Elige la carpeta de trabajo.",
                     "Choose the working folder."),
    "err.run": ("ERROR: %s", "ERROR: %s"),

    # ---- credits
    "cr.present": ("UAT Y FIC PRESENTAN", "UAT AND FIC PRESENT"),
    "cr.tagline": ("ÁRBOLES QUE SE VEN DESDE EL ESPACIO",
                   "TREES SEEN FROM SPACE"),
    "cr.by": ("UN PLUGIN DE", "A PLUGIN BY"),
    "cr.other": ("OTRAS IDEAS", "OTHER IDEAS"),
    "cr.all": ("Otros de nuestros plugins en plugins.qgis.org",
               "More of our plugins at plugins.qgis.org"),
    "cr.footer": ("Ningún árbol fue talado durante la creación del plugin.",
                  "No tree was cut down during the making of this plugin."),
}


# ------------------------------------------------------------ SuperNaranja
# texts of the new tabs, and those of CLAUDIA that change (tab numbers:
# here images are tab 2 and evergreen tab 3)
STRINGS.update({
    "win.subtitle": ("superficie de cítricos con Sentinel-2",
                     "citrus area with Sentinel-2"),
    "tab.zone": ("1 · Zona", "1 · Zone"),
    "tab.images": ("2 · Imágenes", "2 · Images"),
    "tab.evergreen": ("3 · Perennes", "3 · Evergreen"),
    "tab.candidates": ("4 · Candidatos", "4 · Candidates"),
    "tab.validation": ("5 · Validación", "5 · Validation"),
    "home.subtitle": ("Superficie de cítricos con Sentinel-2",
                      "Citrus area with Sentinel-2"),
    "home.species": ("Mapa de cítricos, sin distinguir especie. Haz clic en "
                     "el personaje para cambiarlo.",
                     "Map of citrus, without telling species apart. Click "
                     "the character to swap it."),
    "fruit.to_lemon": ("Clic: pasar a SuperLimón",
                       "Click: switch to SuperLimón"),
    "fruit.to_orange": ("Clic: pasar a SuperNaranja",
                        "Click: switch to SuperNaranja"),
    "im.then": ("Al terminar, calcular perennes (pestaña 3)",
                "When finished, run evergreen (tab 3)"),
    "pl.nocomp": ("Falta el compuesto %s de %s. Calcúlalo en la pestaña 2.",
                  "Composite %s of %s is missing. Compute it in tab 2."),
    "pl.nogrid": ("La carpeta %s no tiene datos de la pestaña 2.",
                  "Folder %s has no data from tab 2."),
    "ev.sec.data.hint": ("La carpeta de trabajo de la pestaña 2.",
                         "The working folder of tab 2."),
    "ct.s1.nokey": ("Planetary Computer: catálogo bien (%d escena); no hace "
                    "falta para cítricos",
                    "Planetary Computer: catalogue fine (%d scene); not "
                    "needed for citrus"),

    # ---- tab 1 · zone
    "zn.sec.crops": ("Cultivos", "Crops"),
    "zn.sec.crops.hint": (
        "La capa de cultivos permanentes. Si tiene un campo de clase, puedes "
        "quedarte solo con algunas (por ejemplo RP); vacío = todas.",
        "The permanent-crop layer. If it has a class field you can keep only "
        "some classes (for example RP); empty = all."),
    "zn.layer": ("Capa de cultivos", "Crop layer"),
    "zn.field": ("Campo de clase", "Class field"),
    "zn.values": ("Clases que se usan", "Classes used"),
    "zn.values.ph": ("separadas por comas; vacío = todas",
                     "comma separated; empty = all"),
    "zn.classes": ("Clases en la capa: %s", "Classes in the layer: %s"),
    "zn.sec.margin": ("Margen y recorte", "Margin and clip"),
    "zn.sec.margin.hint": (
        "Un margen alrededor recoge los huertos que la capa dejó fuera. El "
        "recorte limita la zona a unos municipios.",
        "A margin around picks up orchards the layer left out. The clip "
        "limits the zone to some municipalities."),
    "zn.buf": ("Margen", "Margin"),
    "zn.buf.tip": ("0 = solo los polígonos de la capa.",
                   "0 = only the polygons of the layer."),
    "zn.clip": ("Recortar a otra capa (municipios)",
                "Clip to another layer (municipalities)"),
    "zn.clip.layer": ("Capa de recorte", "Clip layer"),
    "zn.clip.sel": ("Solo los polígonos seleccionados (si hay)",
                    "Only the selected polygons (if any)"),
    "zn.clip.hint": (
        "Para una prueba pequeña, selecciona un municipio (Güémez, Padilla...) "
        "en la capa de municipios.",
        "For a small test, select one municipality (Güémez, Padilla...) in "
        "the municipalities layer."),
    "zn.noclip": ("Elige la capa de recorte.", "Choose the clip layer."),
    "zn.sec.folder": ("Carpeta", "Folder"),
    "zn.sec.folder.hint": (
        "La carpeta de trabajo de todo el proceso. La zona se guarda en "
        "zona/zona.gpkg.",
        "The working folder for the whole process. The zone is saved in "
        "zona/zona.gpkg."),
    "zn.folder": ("Carpeta de trabajo", "Working folder"),
    "zn.run": ("Crear la zona de búsqueda", "Create the search zone"),
    "zn.empty": ("La zona queda vacía: revisa las clases y el recorte.",
                 "The zone is empty: check the classes and the clip."),
    "zn.layername": ("Zona de búsqueda", "Search zone"),
    "zn.done": ("Zona de búsqueda: %s ha, guardada en %s. Ya está puesta "
                "como zona en la pestaña 2.",
                "Search zone: %s ha, saved in %s. It is already set as the "
                "area in tab 2."),

    # ---- tab 4 · candidates
    "cn.sec.data": ("Datos", "Data"),
    "cn.sec.data.hint": (
        "Se rellenan solos con lo último de las pestañas 1 y 3.",
        "Filled in by themselves with the latest from tabs 1 and 3."),
    "cn.cls": ("Mapa de perennes (pestaña 3)", "Evergreen map (tab 3)"),
    "cn.zone": ("Zona de búsqueda (pestaña 1)", "Search zone (tab 1)"),
    "cn.sec.rule": ("Regla", "Rule"),
    "cn.sec.rule.hint": (
        "Qué clases cuentan como candidato a cítrico, y el tamaño mínimo de "
        "una mancha.",
        "Which classes count as citrus candidate, and the minimum size of a "
        "patch."),
    "cn.cls.broad": ("Perenne de hoja ancha", "Evergreen broadleaf"),
    "cn.cls.conifer": ("Coníferas candidatas (no suele hacer falta)",
                       "Candidate conifers (rarely needed)"),
    "cn.min": ("Tamaño mínimo", "Minimum size"),
    "cn.min.tip": (
        "Se quitan las manchas más pequeñas y se rellenan los huecos más "
        "pequeños dentro de una mancha.",
        "Smaller patches are removed and smaller holes inside a patch are "
        "filled."),
    "cn.rule.note": (
        "Las manchas son de huerto, no parcelas de propiedad: dos huertos "
        "juntos salen como una sola.",
        "Patches are orchards, not property plots: two adjacent orchards come "
        "out as one."),
    "cn.sec.group": ("Superficie por municipio", "Area per municipality"),
    "cn.sec.group.hint": (
        "Opcional: las hectáreas de candidatos por municipio o por cualquier "
        "capa de polígonos y campo.",
        "Optional: candidate hectares per municipality or any polygon layer "
        "and field."),
    "cn.group": ("Calcular superficie por grupo", "Compute area per group"),
    "cn.group.layer": ("Capa", "Layer"),
    "cn.group.field": ("Campo", "Field"),
    "cn.nogroup": ("Elige la capa y el campo de los grupos.",
                   "Choose the group layer and field."),
    "cn.nocls": ("Falta el mapa de perennes de la pestaña 3.",
                 "The evergreen map of tab 3 is missing."),
    "cn.nozone": ("Falta la zona de búsqueda de la pestaña 1.",
                  "The search zone of tab 1 is missing."),
    "cn.noclass": ("Marca al menos una clase.", "Check at least one class."),
    "cn.run": ("Sacar candidatos", "Get candidates"),
    "cn.done": ("Candidatos: %d manchas, %s ha (zona: %s ha).",
                "Candidates: %d patches, %s ha (zone: %s ha)."),
    "cn.csv": ("Tabla: %s", "Table: %s"),
    "cn.sum": ("Candidatos a cítrico: %s ha en %d manchas. Sin validar.",
               "Citrus candidates: %s ha in %d patches. Not validated."),
    "cn.layername": ("Candidatos a cítrico", "Citrus candidates"),
    "cn.rastername": ("Candidatos (ráster)", "Candidates (raster)"),
    "cn.citrisat": ("Seguir en CitriSat", "Follow in CitriSat"),
    "cn.citrisat.tip": ("Abre CitriSat para vigilar estos polígonos.",
                        "Opens CitriSat to monitor these polygons."),
    "cn.citrisat.how": (
        "En CitriSat elige la capa «Candidatos a cítrico» como parcelas y el "
        "campo «id» como identificador.",
        "In CitriSat choose the «Citrus candidates» layer as plots and the "
        "«id» field as identifier."),
    "cn.nocitrisat": ("CitriSat no está instalado. Se abre su página.",
                      "CitriSat is not installed. Opening its page."),

    # ---- tab 5 · validation
    "va.sec.sample": ("Muestra", "Sample"),
    "va.sec.sample.hint": (
        "Puntos al azar en los candidatos y en el resto de la zona, para "
        "marcarlos a ojo.",
        "Random points in the candidates and in the rest of the zone, to "
        "label by eye."),
    "va.ncand": ("Puntos en candidatos", "Points in candidates"),
    "va.nrest": ("Puntos en el resto de la zona", "Points in the rest of the zone"),
    "va.rest.tip": (
        "Hacen falta para saber cuántos cítricos se escaparon y para la "
        "superficie con su margen de error.",
        "Needed to know how much citrus was missed and for the area with its "
        "margin of error."),
    "va.seed": ("Semilla", "Seed"),
    "va.seed.tip": ("Con la misma semilla salen los mismos puntos.",
                    "The same seed gives the same points."),
    "va.make": ("Crear puntos", "Create points"),
    "va.howto": (
        "Después: pon la capa de puntos en edición, abre la tabla y rellena "
        "«clase_real» de cada punto mirando una imagen de alta resolución "
        "(un mapa base de satélite). Si no se ve bien, «dudoso»: no cuenta. "
        "Guarda la edición y ve al apartado 2. No mires el mapa de candidatos "
        "mientras marcas.",
        "Then: start editing the points layer, open its table and fill in "
        "«clase_real» for each point looking at high-resolution imagery (a "
        "satellite basemap). If you cannot tell, «unsure»: it does not count. "
        "Save the edits and go to section 2. Do not look at the candidate map "
        "while labelling."),
    "va.nocand": ("Primero saca los candidatos (pestaña 4).",
                  "Get the candidates first (tab 4)."),
    "va.overwrite": ("Ya hay una muestra. ¿Crear otra y perder las marcas?",
                     "There is already a sample. Create a new one and lose "
                     "the labels?"),
    "va.layername": ("Puntos de validación", "Validation points"),
    "va.made": ("%d puntos en candidatos y %d en el resto de la zona.\n\n%s",
                "%d points in candidates and %d in the rest of the zone.\n\n%s"),
    "va.sec.acc": ("Resultados", "Results"),
    "va.sec.acc.hint": (
        "Con los puntos ya marcados y guardados.",
        "With the points labelled and saved."),
    "va.sample": ("Capa de puntos", "Points layer"),
    "va.compute": ("Calcular exactitud y superficie",
                   "Compute accuracy and area"),
    "va.nosample": ("Elige la capa de puntos.", "Choose the points layer."),
    "va.unsaved": ("La capa de puntos tiene cambios sin guardar. Guárdalos "
                   "primero.",
                   "The points layer has unsaved edits. Save them first."),
    "va.r.used": ("Puntos usados: %d en candidatos, %d en el resto "
                  "(%d dudosos o sin marcar, no cuentan).",
                  "Points used: %d in candidates, %d in the rest "
                  "(%d unsure or unlabelled, not counted)."),
    "va.r.ua": ("De lo que el mapa llama candidato, es cítrico: %s",
                "Of what the map calls candidate, citrus: %s"),
    "va.r.pa": ("De los cítricos que hay, el mapa encuentra: %s",
                "Of the citrus there is, the map finds: %s"),
    "va.r.oa": ("Acierto global: %s", "Overall accuracy: %s"),
    "va.r.mapped": ("Superficie de candidatos: %s ha",
                    "Candidate area: %s ha"),
    "va.r.citrus": ("Superficie de cítricos estimada: %s ± %s ha (95 %%)",
                    "Estimated citrus area: %s ± %s ha (95 %%)"),
    "va.r.what": ("Qué es cada cosa en la muestra:",
                  "What each stratum is in the sample:"),
    "va.st.candidato": ("candidatos", "candidates"),
    "va.st.resto": ("resto de la zona", "rest of the zone"),
    "va.r.few": ("Ojo: menos de 30 puntos útiles en algún estrato; las "
                 "cifras son poco fiables.",
                 "Note: fewer than 30 usable points in a stratum; the figures "
                 "are not reliable."),
    "va.r.csv": ("Tabla: %s", "Table: %s"),
    "va.ref": (
        "Estimadores estratificados de Olofsson et al. (2014), Remote Sensing "
        "of Environment 148, 42–57. La superficie de cítricos es la de la "
        "zona de búsqueda: fuera de ella no se mira.",
        "Stratified estimators of Olofsson et al. (2014), Remote Sensing of "
        "Environment 148, 42–57. The citrus area is that of the search zone: "
        "nothing outside it is looked at."),

    # ---- credits
    "cr.tagline": ("CÍTRICOS QUE SE VEN DESDE EL ESPACIO",
                   "CITRUS SEEN FROM SPACE"),
    "cr.by": ("UN PLUGIN DE", "A PLUGIN BY"),
    "cr.based": ("A PARTIR DE", "BUILT ON"),
    "cr.footer.naranja": (
        "Ninguna naranja fue exprimida durante la creación del plugin.",
        "No orange was squeezed during the making of this plugin."),
    "cr.footer.limon": (
        "Ningún limón fue exprimido durante la creación del plugin.",
        "No lemon was squeezed during the making of this plugin."),
})

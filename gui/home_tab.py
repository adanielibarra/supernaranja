"""Home tab: logos, the character (one click swaps SuperNaranja and
SuperLimón), language selector and instructions."""

import configparser
import os

from qgis.PyQt.QtCore import QSize, Qt, pyqtSignal
from qgis.PyQt.QtGui import QIcon, QPixmap
from qgis.PyQt.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QLabel,
                                 QTextBrowser, QToolButton, QVBoxLayout,
                                 QWidget)

from ..core import fruit, i18n
from ..core.compat import qenum
from .translatable import Translatable

PLUGIN_DIR = os.path.dirname(os.path.dirname(__file__))
LOGO_HEIGHT = 64


def plugin_version():
    cp = configparser.ConfigParser()
    try:
        cp.read(os.path.join(PLUGIN_DIR, "metadata.txt"), encoding="utf-8")
        return cp.get("general", "version")
    except Exception:
        return "?"


HTML = {
    "es": """
<h3>Qué hace</h3>
<p>Busca la superficie de <b>cítricos</b> con Sentinel-2 dentro de una
zona de cultivos permanentes, y deja los huertos como polígonos para
seguirlos después con <b>CitriSat</b>. SuperNaranja y SuperLimón hacen
exactamente lo mismo: el mapa es de cítricos, <b>sin distinguir
especie</b> (naranja, limón, toronja o mandarina).</p>

<h3>Pasos</h3>
<ol>
<li><b>Zona</b>: la capa de cultivos permanentes (por ejemplo, la de uso del
suelo), si quieres solo algunas clases, con un margen alrededor y, si
quieres, recortada a unos municipios. Se guarda en la carpeta de trabajo y
pasa sola a la pestaña 2.</li>
<li><b>Imágenes</b>: composiciones de Sentinel-2 en secas y en lluvias
(ventanas de Tamaulipas por defecto), como en CLAUDIA.</li>
<li><b>Perennes</b>: lo que está verde en las dos estaciones. Un huerto
regado sigue verde en secas; el cultivo de temporal y buena parte del
matorral, no.</li>
<li><b>Candidatos</b>: lo perenne dentro de la zona, sin las manchas
menores que el tamaño mínimo, convertido en polígonos con su superficie, y
las hectáreas por municipio. El botón <i>Seguir en CitriSat</i> abre
CitriSat para vigilar esos polígonos.</li>
<li><b>Validación</b>: puntos al azar en los candidatos y en el resto de la
zona. Se marcan a ojo sobre imagen de alta resolución (cítrico, otro frutal,
cultivo anual, monte, otro o dudoso) y el plugin calcula cuánto acierta el
mapa y la superficie de cítricos con su margen de error.</li>
</ol>

<h3>Antes de fiarse del mapa</h3>
<ul>
<li>Sin validar, la capa son <b>candidatos a cítrico</b>, no cítricos.</li>
<li>Mango, aguacate, caña de azúcar, huertos abandonados y vegetación de
ribera pueden salir como candidatos.</li>
<li>Las plantaciones jóvenes, con más suelo que copa, se escapan.</li>
<li>Las manchas son de huerto, no parcelas de propiedad.</li>
<li>Los umbrales de fábrica son un punto de partida, no están calibrados
para ninguna zona.</li>
</ul>

<h3>Origen</h3>
<p>Las pestañas 2 y 3 son las de <b>CLAUDIA</b>; el seguimiento por
parcela es <b>CitriSat</b>. Facultad de Ingeniería y Ciencias, Universidad
Autónoma de Tamaulipas.</p>
<p>Datos: contiene datos modificados de Copernicus Sentinel [año de los
datos], servidos por Earth Search (Element 84).</p>
""",
    "en": """
<h3>What it does</h3>
<p>It maps the <b>citrus</b> area with Sentinel-2 inside a zone of
permanent crops, and leaves the orchards as polygons to be followed later
with <b>CitriSat</b>. SuperNaranja and SuperLimón do exactly the same: the
map is of citrus, <b>without telling species apart</b> (orange, lemon,
grapefruit or mandarin).</p>

<h3>Steps</h3>
<ol>
<li><b>Zone</b>: the permanent-crop layer (for example, the land-use one),
only some classes if you wish, with a margin around it and, optionally,
clipped to some municipalities. It is saved in the working folder and goes
to tab 2 by itself.</li>
<li><b>Images</b>: Sentinel-2 composites in the dry season and in the
rains (Tamaulipas windows by default), as in CLAUDIA.</li>
<li><b>Evergreen</b>: what is green in both seasons. An irrigated orchard
stays green in the dry season; rain-fed crops and much of the scrub do
not.</li>
<li><b>Candidates</b>: the evergreen pixels inside the zone, without the
clumps smaller than the minimum size, as polygons with their area, and the
hectares per municipality. The <i>Follow in CitriSat</i> button opens
CitriSat to monitor those polygons.</li>
<li><b>Validation</b>: random points in the candidates and in the rest of
the zone. They are labelled by eye on high-resolution imagery (citrus,
other fruit tree, annual crop, forest, other or unsure) and the plugin
computes how often the map is right and the citrus area with its margin of
error.</li>
</ol>

<h3>Before trusting the map</h3>
<ul>
<li>Until validated, the layer is <b>citrus candidates</b>, not
citrus.</li>
<li>Mango, avocado, sugar cane, abandoned orchards and riparian vegetation
may come out as candidates.</li>
<li>Young plantations, with more soil than canopy, are missed.</li>
<li>The patches are orchards, not property plots.</li>
<li>The default thresholds are a starting point, not calibrated for any
area.</li>
</ul>

<h3>Origin</h3>
<p>Tabs 2 and 3 are those of <b>CLAUDIA</b>; plot monitoring is
<b>CitriSat</b>. Facultad de Ingeniería y Ciencias, Universidad Autónoma de
Tamaulipas.</p>
<p>Data: contains modified Copernicus Sentinel data [year of the data],
served by Earth Search (Element 84).</p>
""",
}


class HomeTab(QWidget, Translatable):
    languageChanged = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        strip = QFrame()
        hl = QHBoxLayout(strip)
        hl.setContentsMargins(16, 10, 16, 10)
        for i, name in enumerate(("uat.png", "fic.png")):
            lab = QLabel()
            pm = QPixmap(os.path.join(PLUGIN_DIR, "logos", name))
            if not pm.isNull():
                lab.setPixmap(pm.scaledToHeight(
                    LOGO_HEIGHT, Qt.TransformationMode.SmoothTransformation))
            if i:
                hl.addSpacing(18)
            hl.addWidget(lab)
        hl.addStretch()
        # the character: one click swaps SuperNaranja and SuperLimón
        self.btn_fruit = QToolButton(strip)
        self.btn_fruit.setObjectName("supernaranja_fruit")
        self.btn_fruit.setIconSize(QSize(110, 110))
        self.btn_fruit.setAutoRaise(True)
        self.btn_fruit.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_fruit.setStyleSheet("QToolButton { background: transparent;"
                                     " border: none; }")
        self.btn_fruit.clicked.connect(lambda *_: fruit.toggle())
        hl.addWidget(self.btn_fruit)
        lay.addWidget(strip)

        head = QHBoxLayout()
        tbox = QVBoxLayout()
        self.title = QLabel()
        tbox.addWidget(self.title)
        self.subtitle = QLabel()
        self._t(self.subtitle.setText, "home.subtitle")
        self.version = QLabel()
        self._t(self.version.setText, "home.version", plugin_version())
        self.species = QLabel()
        self.species.setStyleSheet("color: gray;")
        self._t(self.species.setText, "home.species")
        tbox.addWidget(self.subtitle)
        tbox.addWidget(self.species)
        tbox.addWidget(self.version)
        head.addLayout(tbox)
        head.addStretch()
        self.lbl_lang = QLabel()
        self._t(self.lbl_lang.setText, "home.language")
        self.cb_lang = QComboBox()
        for code, name in i18n.LANGS.items():
            self.cb_lang.addItem(name, code)
        self.cb_lang.setCurrentIndex(self.cb_lang.findData(i18n.lang()))
        self.cb_lang.currentIndexChanged.connect(self._lang_changed)
        head.addWidget(self.lbl_lang)
        head.addWidget(self.cb_lang)
        lay.addLayout(head)

        self.text = QTextBrowser()
        self.text.setOpenExternalLinks(True)
        lay.addWidget(self.text, 1)
        self._show_fruit()
        fruit.on_change(self._show_fruit)
        self.destroyed.connect(lambda *_: fruit.off_change(self._show_fruit))
        self._retranslate_extra()

    def _show_fruit(self, *_):
        cur = fruit.current()
        self.btn_fruit.setIcon(QIcon(fruit.image(cur)))
        key = ("fruit.to_lemon" if fruit.other(cur) == "limon"
               else "fruit.to_orange")
        self.btn_fruit.setToolTip(i18n.tr(key))
        self.title.setText(
            "<span style='font-size:20pt; font-weight:700; color:%s'>%s"
            "</span>" % (fruit.colour("dark", cur), fruit.name(cur)))

    def _lang_changed(self):
        code = self.cb_lang.currentData()
        i18n.set_lang(code)
        try:
            i18n.save_lang(code)
        except Exception as e:  # the choice still applies to this session
            from qgis.core import QgsMessageLog, Qgis
            QgsMessageLog.logMessage("Language not saved: %s" % e,
                                     "SuperNaranja",
                                     qenum(Qgis, "MessageLevel", "Warning"))
        self.languageChanged.emit(code)

    def _retranslate_extra(self):
        self.text.setHtml(HTML[i18n.lang()])
        self._show_fruit()
        idx = self.cb_lang.findData(i18n.lang())
        if idx != self.cb_lang.currentIndex():
            self.cb_lang.blockSignals(True)
            self.cb_lang.setCurrentIndex(idx)
            self.cb_lang.blockSignals(False)

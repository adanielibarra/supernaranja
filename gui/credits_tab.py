"""Last tab: the credits, as the end titles of a film. One click on the
poster swaps SuperNaranja and SuperLimón."""

import html
import os

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QPixmap
from qgis.PyQt.QtWidgets import (QFrame, QHBoxLayout, QLabel, QScrollArea,
                                 QVBoxLayout, QWidget)

from ..core import catalog, fruit
from ..core.i18n import lang, tr
from .translatable import Translatable

PLUGIN_DIR = os.path.dirname(os.path.dirname(__file__))
AUTHORS = ("DANIEL IBARRA MARINAS", "ALEJANDRO FENOLLAR RUEDA",
           "VICENTE PAUL SALDIVAR ALONSO", "ALEJANDRA ALEMÁN BÁEZ")
BACKGROUND = "#0b1020"
CSS = """
p { color: #e8e8f0; }
.small { color: #9aa3c0; font-size: 9pt; letter-spacing: 3px; }
.title { color: %(title)s; font-size: 30pt; font-weight: 700;
         letter-spacing: 6px; }
.role { color: #9aa3c0; font-size: 9pt; letter-spacing: 3px; }
.name { color: #ffffff; font-size: 15pt; font-weight: 600;
        letter-spacing: 2px; }
.film { color: #ffffff; font-size: 11pt; font-weight: 600; }
.syn { color: #9aa3c0; font-size: 9pt; font-style: italic; }
a { color: %(title)s; text-decoration: none; }
"""
TOOLTIP_CSS = ("QToolTip { color: #ffffff; background-color: #1b2340; "
               "border: 1px solid #ffd83a; padding: 4px; }")


def _pic(name, height):
    lab = QLabel()
    lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
    pm = QPixmap(os.path.join(PLUGIN_DIR, *name.split("/")))
    if not pm.isNull():
        lab.setPixmap(pm.scaledToHeight(
            height, Qt.TransformationMode.SmoothTransformation))
    lab.setStyleSheet("background: transparent;")
    return lab


class _Poster(QLabel):
    def mousePressEvent(self, e):  # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton:
            fruit.toggle()
        super().mousePressEvent(e)


class CreditsTab(QWidget, Translatable):
    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.Shape.NoFrame)
        sc.setStyleSheet("QScrollArea, #creditsPage { background: %s; }"
                         % BACKGROUND)
        page = QWidget()
        page.setObjectName("creditsPage")
        v = QVBoxLayout(page)
        v.setContentsMargins(16, 18, 16, 18)
        logos = QHBoxLayout()
        logos.addStretch(1)
        logos.addWidget(_pic("logos/uat.png", 40))
        logos.addSpacing(18)
        logos.addWidget(_pic("logos/fic.png", 40))
        logos.addStretch(1)
        v.addLayout(logos)
        self.top = self._text()
        v.addWidget(self.top)
        self.poster = _Poster()
        self.poster.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.poster.setStyleSheet("QLabel { background: transparent; } "
                                  + TOOLTIP_CSS)
        self.poster.setCursor(Qt.CursorShape.PointingHandCursor)
        v.addWidget(self.poster)
        self.body = self._text()
        v.addWidget(self.body)
        v.addStretch(1)
        sc.setWidget(page)
        outer.addWidget(sc)
        fruit.on_change(self._fruit_changed)
        self.destroyed.connect(
            lambda *_: fruit.off_change(self._fruit_changed))
        self._t(lambda _: self.render(), "tab.credits")

    @staticmethod
    def _text():
        lab = QLabel()
        lab.setTextFormat(Qt.TextFormat.RichText)
        lab.setAlignment(Qt.AlignmentFlag.AlignHCenter
                         | Qt.AlignmentFlag.AlignTop)
        lab.setWordWrap(True)
        lab.setOpenExternalLinks(True)
        lab.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextBrowserInteraction)
        lab.setStyleSheet("background: transparent;")
        return lab

    def _fruit_changed(self, *_):
        self.render()

    def render(self):
        e = html.escape
        cur = fruit.current()
        css = CSS % {"title": fruit.colour("main", cur)}
        pm = QPixmap(fruit.image(cur))
        if not pm.isNull():
            self.poster.setPixmap(pm.scaledToHeight(
                230, Qt.TransformationMode.SmoothTransformation))
        self.poster.setToolTip(tr("fruit.to_lemon" if fruit.other(cur)
                                  == "limon" else "fruit.to_orange"))
        self.top.setText('<style>%s</style><p class="small">%s</p>'
                         % (css, e(tr("cr.present"))))
        authors = "\n".join('<p class="name">%s</p>' % e(a) for a in AUTHORS)
        self.body.setText("""<style>%(css)s</style>
<p class="title">%(title)s</p>
<p class="small">%(tagline)s</p>
<p>&nbsp;</p>
<p class="role">%(by)s</p>
%(authors)s
<p>&nbsp;</p>
<p class="role">%(based)s</p>
<p class="film">CLAUDIA · CitriSat</p>
<p>&nbsp;</p>
<p class="role">%(other)s</p>
<p>&nbsp;</p>
%(catalog)s
<p><a href="%(page)s">%(all)s</a></p>
<p>&nbsp;</p>
<p class="syn">%(footer)s</p>""" % {
            "css": css,
            "title": e(fruit.name(cur).upper()),
            "tagline": e(tr("cr.tagline")),
            "by": e(tr("cr.by")),
            "authors": authors,
            "based": e(tr("cr.based")),
            "other": e(tr("cr.other")),
            "catalog": catalog.html_block(lang()),
            "page": catalog.USER_PAGE,
            "all": e(tr("cr.all")),
            "footer": e(tr("cr.footer." + cur)),
        })

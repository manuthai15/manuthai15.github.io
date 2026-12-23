"""Affichage du PDF au centre et outils à la souris."""
import math
from collections import OrderedDict

import pymupdf as mu
from PySide6.QtCore import QEvent, QMimeData, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QDrag, QEventPoint, QFont, QIcon, QImage, QMouseEvent, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QApplication, QGraphicsItem, QGraphicsObject, QGraphicsPathItem, QGraphicsRectItem, QGraphicsScene,
                               QGraphicsView, QLineEdit, QListView, QListWidget, QListWidgetItem, QMenu, QPlainTextEdit)

import moteur as m
from themes import C

ECART = 16
BLEU = QColor("#1F4E9E")


def image_page(page, echelle):
    r = page.rect
    echelle = min(echelle, (30e6 / max(1, r.width * r.height)) ** 0.5)
    px = page.get_pixmap(matrix=mu.Matrix(echelle, echelle), alpha=False)
    return QImage(px.samples, px.width, px.height, px.stride, QImage.Format_RGB888).copy()


class PageItem(QGraphicsItem):
    def __init__(self, vue, n, w, h):
        super().__init__()
        self.vue, self.n, self.w, self.h = vue, n, w, h

    def boundingRect(self):
        return QRectF(-3, -3, self.w + 8, self.h + 8)

    def paint(self, p, opt, widget=None):
        p.fillRect(QRectF(2, 2, self.w + 1, self.h + 1), QColor(0, 0, 0, 38))
        p.fillRect(QRectF(0, 0, self.w, self.h), Qt.white)
        pm = self.vue.pixmap(self.n)
        if pm:
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawPixmap(QRectF(0, 0, self.w, self.h), pm, QRectF(pm.rect()))


class Flottant(QGraphicsObject):
    """Image ou signature à placer : on la déplace, on tire le coin, on valide."""

    def __init__(self, vue, image, octets, w):
        super().__init__()
        self.vue, self.pm, self.octets = vue, QPixmap.fromImage(image), octets
        self.ratio = image.height() / max(1, image.width())
        self.w = w
        self.mode = None
        self.setZValue(50)
        self.setCursor(Qt.SizeAllCursor)
        self.setAcceptHoverEvents(True)

    @property
    def h(self):
        return self.w * self.ratio

    def u(self):
        return 1 / self.vue.zoom

    def boundingRect(self):
        u = self.u()
        return QRectF(-10 * u, -36 * u, max(self.w, 60 * u) + 20 * u, self.h + 48 * u)

    def boutons(self):
        u = self.u()
        return QRectF(0, -33 * u, 28 * u, 26 * u), QRectF(32 * u, -33 * u, 28 * u, 26 * u)

    def coin(self):
        u = self.u()
        return QRectF(self.w - 7 * u, self.h - 7 * u, 14 * u, 14 * u)

    def paint(self, p, o, w=None):
        u = self.u()
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.drawPixmap(QRectF(0, 0, self.w, self.h), self.pm, QRectF(self.pm.rect()))
        p.setPen(QPen(BLEU, 1.5 * u, Qt.DashLine))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(0, 0, self.w, self.h))
        p.setPen(QPen(Qt.white, 2 * u))
        p.setBrush(BLEU)
        p.drawEllipse(self.coin())
        for r, c, ok in zip(self.boutons(), ("#1E8E4E", "#C23B3B"), (1, 0)):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(c))
            p.drawRoundedRect(r, 5 * u, 5 * u)
            p.setPen(QPen(Qt.white, 2.2 * u, Qt.SolidLine, Qt.RoundCap))
            cx, cy = r.center().x(), r.center().y()
            pts = [(-5, 0, -1, 4), (-1, 4, 6, -4)] if ok else [(-4, -4, 4, 4), (4, -4, -4, 4)]
            for a, b, c2, d in pts:
                p.drawLine(QPointF(cx + a * u, cy + b * u), QPointF(cx + c2 * u, cy + d * u))

    def mousePressEvent(self, e):
        ok, non = self.boutons()
        if ok.contains(e.pos()):
            QTimer.singleShot(0, self.vue.valider)
        elif non.contains(e.pos()):
            QTimer.singleShot(0, self.vue.abandonner)
        else:
            u = self.u()
            self.mode = "coin" if self.coin().adjusted(-6 * u, -6 * u, 6 * u, 6 * u).contains(e.pos()) else "bouge"
            self.depart = e.pos()

    def mouseMoveEvent(self, e):
        if self.mode == "coin":
            self.prepareGeometryChange()
            self.w = max(12, e.pos().x(), e.pos().y() / self.ratio)
        elif self.mode == "bouge":
            self.setPos(self.pos() + e.pos() - self.depart)

    def mouseReleaseEvent(self, e):
        self.mode = None


class Poignee(QGraphicsRectItem):
    """Petite barre au-dessus du texte en cours de modification, pour le déplacer."""

    def __init__(self, vue):
        super().__init__()
        self.vue = vue
        self.setBrush(BLEU)
        self.setPen(Qt.NoPen)
        self.setCursor(Qt.SizeAllCursor)
        self.setZValue(60)
        self.setToolTip("Tire ici pour déplacer le texte")

    def mousePressEvent(self, e):
        self.dernier = e.scenePos()

    def mouseMoveEvent(self, e):
        d = e.scenePos() - self.dernier
        self.dernier = e.scenePos()
        self.vue.bouger_editeur(d)


class Vue(QGraphicsView):
    page_changee = Signal(int)
    zoom_change = Signal(float)
    info = Signal(str)

    def __init__(self, onglet):
        super().__init__()
        self.o, self.f = onglet, onglet.f       # onglet, fenêtre
        self.sc = QGraphicsScene(self)
        self.setScene(self.sc)
        self.setBackgroundBrush(QColor(C["toile"]))
        self.setFrameShape(QGraphicsView.NoFrame)
        self.setMouseTracking(True)
        self.setTransformationAnchor(QGraphicsView.AnchorViewCenter)
        self.setViewportUpdateMode(QGraphicsView.SmartViewportUpdate)
        self.zoom, self.ajuste, self._ajustement = 1.0, "largeur", False
        self.items_p, self.cache = [], OrderedDict()
        self.minuteur = QTimer(self, singleShot=True, interval=140, timeout=self._net)
        self.flou = False
        self.outil = "main"
        self._prise = None
        self._doigts = None
        self.viewport().setAttribute(Qt.WA_AcceptTouchEvents)
        self.debut = self.apercu = self.editeur = self.flottant = None
        self.traits, self.survols, self.trouves = [], [], []
        self.selection = ""
        self.courante = 0
        self.verticalScrollBar().valueChanged.connect(self._defile)

    # ------------------------------------------------------------ construction
    @property
    def doc(self):
        return self.o.d.doc

    def construire(self, garder=True):
        v = self.verticalScrollBar().value() if garder else 0
        self._oublier()
        self.sc.clear()
        self.items_p, self.trouves, self.survols = [], [], []
        self.cache.clear()
        y, larg = ECART, 0
        for n in range(self.doc.page_count):
            r = self.doc[n].rect
            it = PageItem(self, n, r.width, r.height)
            it.setPos(-r.width / 2, y)
            self.sc.addItem(it)
            self.items_p.append(it)
            y += r.height + ECART
            larg = max(larg, r.width)
        self.sc.setSceneRect(-larg / 2 - ECART, 0, larg + 2 * ECART, y)
        self.larg = larg
        self.ajuster()
        if garder:
            self.verticalScrollBar().setValue(v)
        self._defile()

    def _oublier(self):
        self.debut = self.apercu = self.editeur = self.flottant = self.poignee = None
        self.traits = []

    def rafraichir(self, n):
        self.cache.pop(n, None)
        if n < len(self.items_p):
            self.items_p[n].update()

    def pixmap(self, n):
        ech = self.zoom * self.devicePixelRatioF()
        c = self.cache.get(n)
        if c and (abs(c[0] - ech) < 0.01 or self.flou):
            self.cache.move_to_end(n)
            return c[1]
        try:
            pm = QPixmap.fromImage(image_page(self.doc[n], ech))
        except Exception:
            return None
        self.cache[n] = (ech, pm)
        self.cache.move_to_end(n)
        while len(self.cache) > 10:
            self.cache.popitem(last=False)
        return pm

    def _net(self):
        self.flou = False
        self.viewport().update()

    # ------------------------------------------------------------ zoom et position
    def mettre_zoom(self, z, ajuste=None):
        z = max(0.1, min(8, z))
        self.ajuste = ajuste
        if abs(z - self.zoom) > 1e-4 or self.transform().m11() != z:
            self.zoom = z
            self.flou = True
            self.resetTransform()
            self.scale(z, z)
            self.minuteur.start()
            self._placer_poignee()
        self.zoom_change.emit(z)

    def ajuster(self, mode=None):
        mode = mode or self.ajuste
        if not self.items_p or not mode or self._ajustement:
            return
        self._ajustement = True         # changer le zoom peut redimensionner la vue, qui rappellerait ajuster
        n = min(self.courante, len(self.items_p) - 1)       # le zoom fait défiler : on retient où on était
        haut = self.mapToScene(0, 0).y()
        try:
            for _ in range(2):
                taille = self.viewport().size()
                w = max(100, taille.width() - 4)
                if mode == "largeur":
                    self.mettre_zoom(min(w / (self.larg + 2 * ECART), 2.2), mode)
                else:
                    it = self.items_p[n]
                    self.mettre_zoom(min(w / (it.w + 2 * ECART), taille.height() / (it.h + 2 * ECART)), mode)
                if self.viewport().size() == taille:
                    break
            if mode == "largeur":
                self.verticalScrollBar().setValue(round(haut * self.zoom))
            else:
                self.aller(n)
        finally:
            self._ajustement = False

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.ajuster()

    def aller(self, n, rect=None):
        if not 0 <= n < len(self.items_p):
            return
        it = self.items_p[n]
        if rect is not None:
            self.ensureVisible(QRectF(it.x() + rect.x0, it.y() + rect.y0, rect.width, rect.height), 80, 120)
        else:
            self.verticalScrollBar().setValue(int((it.y() - ECART / 2) * self.zoom))
        self._defile()

    def _defile(self, *_):
        if not self.items_p:
            return
        y = self.mapToScene(0, self.viewport().height() // 3).y()
        n = 0
        for it in self.items_p:
            if it.y() <= y:
                n = it.n
        if n != self.courante:
            self.courante = n
            self.page_changee.emit(n)

    def zoomer_sur(self, facteur, pos):
        """Zoome en gardant sous la souris (ou entre les doigts) le même endroit de la page."""
        pos = pos.toPoint() if isinstance(pos, QPointF) else pos
        s = self.mapToScene(pos)
        self.mettre_zoom(self.zoom * facteur)
        d = self.mapFromScene(s) - pos
        self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() + d.x())
        self.verticalScrollBar().setValue(self.verticalScrollBar().value() + d.y())

    def viewportEvent(self, e):
        if e.type() in (QEvent.TouchBegin, QEvent.TouchUpdate, QEvent.TouchEnd, QEvent.TouchCancel):
            self._toucher(e)
            e.accept()
            return True
        return super().viewportEvent(e)

    def _toucher(self, e):
        """Écran tactile : un doigt fait comme la souris, deux doigts zooment et déplacent la page."""
        pts = [self.viewport().mapFromGlobal(q.globalPosition()) for q in e.points() if q.state() != QEventPoint.State.Released]
        t = self._doigts            # None, ("attente", départ), ("souris", dernier) ou ("deux", écart, milieu)
        if e.type() == QEvent.TouchCancel:
            if t and t[0] == "souris":
                self._comme_souris(QEvent.MouseButtonRelease, t[1])
            self._doigts = None
        elif len(pts) >= 2:
            a, b = pts[0], pts[1]
            ecart, milieu = math.hypot(a.x() - b.x(), a.y() - b.y()), (a + b) / 2
            if t and t[0] == "deux":
                if ecart > 10 and t[1] > 10:
                    self.zoomer_sur(ecart / t[1], t[2])
                self._pousser(milieu - t[2])
            else:                   # le deuxième doigt arrive : on oublie ce que faisait le premier
                self.debut = self.fin = self._prise = None
                self.traits = []
                self.effacer_apercu()
            self._doigts = ("deux", ecart, milieu)
        elif len(pts) == 1 and not (t and t[0] == "deux"):
            q = pts[0]
            if t is None:
                self._doigts = ("attente", q)
            elif t[0] == "souris" or (q - t[1]).manhattanLength() > 6:
                if t[0] == "attente":
                    self._comme_souris(QEvent.MouseButtonPress, t[1])
                self._comme_souris(QEvent.MouseMove, q)
                self._doigts = ("souris", q)
        elif not pts:
            if t and t[0] != "deux":
                if t[0] == "attente":
                    self._comme_souris(QEvent.MouseButtonPress, t[1])
                self._comme_souris(QEvent.MouseButtonRelease, t[1])
            self._doigts, self._reste = None, QPointF()

    def _comme_souris(self, genre, pos):
        monde = QPointF(self.viewport().mapToGlobal(pos.toPoint()))
        QApplication.sendEvent(self.viewport(), QMouseEvent(
            genre, pos, monde, Qt.NoButton if genre == QEvent.MouseMove else Qt.LeftButton,
            Qt.NoButton if genre == QEvent.MouseButtonRelease else Qt.LeftButton, Qt.NoModifier))

    def mouseDoubleClickEvent(self, e):
        """Avec la main : double-clic pour agrandir à cet endroit, encore pour revenir à la page entière."""
        if self.outil != "deplacer" or e.button() != Qt.LeftButton or self._dans_editeur(e.position()) or self.editeur is not None:
            return super().mouseDoubleClickEvent(e)
        n, p = self.lieu(e.position())
        if n is not None and any(c["rect"].contains((p.x(), p.y())) for c in self.o.champs(n)):
            return
        if self.ajuste:
            self.zoomer_sur(2, e.position())
        else:
            self.ajuster("largeur")

    def wheelEvent(self, e):
        if e.modifiers() & Qt.ControlModifier:
            # un cran de molette = 15 % ; un pavé tactile envoie de tout petits crans
            self.zoomer_sur(1.15 ** (max(-240, min(240, e.angleDelta().y())) / 120), e.position())
        else:
            super().wheelEvent(e)

    # ------------------------------------------------------------ outils
    CURSEURS = {"deplacer": Qt.OpenHandCursor, "main": Qt.ArrowCursor, "editer": Qt.IBeamCursor, "texte": Qt.IBeamCursor}

    def choisir_outil(self, outil):
        self.valider()
        self.outil = outil
        self.viewport().setCursor(self.CURSEURS.get(outil, Qt.CrossCursor))
        self._effacer(self.survols)
        self.effacer_apercu()
        self.selection = ""

    def _effacer(self, items):
        for i in items:
            if i.scene():
                self.sc.removeItem(i)
        items.clear()

    def effacer_apercu(self):
        if self.apercu is not None and self.apercu.scene():
            self.sc.removeItem(self.apercu)
        self.apercu = None

    def lieu(self, pos):
        """(numéro de page, point dans la page) sous la souris, ou la page la plus proche."""
        s = self.mapToScene(pos.toPoint() if isinstance(pos, QPointF) else pos)
        for it in self.items_p:
            if it.y() - ECART / 2 <= s.y() <= it.y() + it.h + ECART / 2:
                return it.n, QPointF(s.x() - it.x(), s.y() - it.y())
        return None, None

    def dans(self, n, p):
        it = self.items_p[n]
        return QPointF(max(0, min(it.w, p.x())), max(0, min(it.h, p.y())))

    def _rect_item(self, n, r, couleur, fond=None, style=Qt.SolidLine):
        it = QGraphicsRectItem(QRectF(r.x0, r.y0, r.width, r.height), self.items_p[n])
        pen = QPen(QColor(couleur), 1.4, style)
        pen.setCosmetic(True)
        it.setPen(pen if couleur != "none" else Qt.NoPen)
        it.setBrush(QBrush(fond) if fond else Qt.NoBrush)
        it.setZValue(20)
        return it

    def _dans_editeur(self, pos):
        it = self.itemAt(pos.toPoint())
        return it is not None and it in (self.editeur, self.flottant, getattr(self, "poignee", None))

    def mousePressEvent(self, e):
        if e.button() == Qt.MiddleButton:
            self._main = e.position()
            return
        if self._dans_editeur(e.position()):
            return super().mousePressEvent(e)
        if e.button() != Qt.LeftButton:
            return
        if self.flottant is not None:
            return      # il faut valider ou annuler avec les boutons
        occupe = self.editeur is not None
        self.valider()
        n, p = self.lieu(e.position())
        self.effacer_apercu()
        self.selection = ""
        if n is None or occupe:
            return
        o = self.outil
        try:
            if o == "deplacer":      # la main : glisser déplace la page, un simple clic agit au relâchement
                self._prise = (e.position(), e.position(), n, p)
                self.viewport().setCursor(Qt.ClosedHandCursor)
            elif o == "main":
                if self._champ(n, p) or self._annot(n, p, e.globalPosition().toPoint()):
                    return
                self.debut = (n, p)
            elif o == "editer":
                self._editer(n, p, e.globalPosition().toPoint())
            elif o == "texte":
                s = self.f.panneau.style
                self.ouvrir_editeur(n, p.x(), p.y(), "", s, lambda t, dec, s: self.o.agir(
                    m.ajouter_texte, n, (p.x() + dec[0], p.y() + dec[1]), t, s["taille"], s["couleur"], s["famille"],
                    s["gras"], s["italique"], pages=[n]) if t.strip() else None)
            elif o == "note":
                t = self.f.demander_texte("Ajouter une note", "")
                if t:
                    self._annoter(n, "note", (p.x(), p.y()), t)
            elif o in ("coche", "croix", "date"):
                self._marque(n, p, o)
            else:
                self.debut = (n, self.dans(n, p))
                self.traits = [self.debut[1]]
        except m.Refus as x:
            self.f.alerte(str(x))

    def _pousser(self, d):
        """Déplace la page de d, en gardant les fractions de pixel pour rester collé à la souris."""
        d = d + getattr(self, "_reste", QPointF())
        x, y = round(d.x()), round(d.y())
        self._reste = QPointF(d.x() - x, d.y() - y)
        self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - x)
        self.verticalScrollBar().setValue(self.verticalScrollBar().value() - y)

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.MiddleButton and getattr(self, "_main", None):
            d = e.position() - self._main
            self._main = e.position()
            return self._pousser(d)
        if self._prise and e.buttons() & Qt.LeftButton:
            depart, avant, n, p = self._prise
            if n is not None and (e.position() - depart).manhattanLength() < 5:
                return
            self._prise = (depart, e.position(), None, None)      # n = None : on déplace, ce n'est plus un clic
            return self._pousser(e.position() - avant)
        if self.debut is None:
            super().mouseMoveEvent(e)
            if not e.buttons():
                self._survol(e.position())
            return
        n, a = self.debut
        it = self.items_p[n]
        s = self.mapToScene(e.position().toPoint())
        b = self.dans(n, QPointF(s.x() - it.x(), s.y() - it.y()))
        self.effacer_apercu()
        o, st = self.outil, self.f.panneau.style
        coul = QColor.fromRgbF(*st["couleur"])
        path = QPainterPath()
        pen, brosse = QPen(coul, st["epaisseur"]), Qt.NoBrush
        r = QRectF(a, b).normalized()
        if o in ("main", "surligner", "souligner", "barrer"):
            rects, self.selection = m.mots_entre(self.doc[n], (a.x(), a.y()), (b.x(), b.y()))
            if (a - b).manhattanLength() < 4:
                rects, self.selection = [], ""
            self.rects = rects
            for q in rects:
                path.addRect(QRectF(q.x0, q.y0, q.width, q.height))
            pen = Qt.NoPen
            c = QColor(BLEU if o == "main" else coul)
            c.setAlpha(80)
            brosse = c
        elif o == "encre":
            self.traits.append(b)
            path.moveTo(self.traits[0])
            for q in self.traits[1:]:
                path.lineTo(q)
        elif o in ("trait", "fleche"):
            path.moveTo(a)
            path.lineTo(b)
        elif o == "ellipse":
            path.addEllipse(r)
        else:
            path.addRect(r)
            if o in ("recadrer", "zone") or o.startswith("f_"):
                pen = QPen(BLEU, 1.5, Qt.DashLine)
                pen.setCosmetic(True)
            elif o == "caviarder":
                pen, brosse = QPen(Qt.red, 1), QColor(0, 0, 0, 150)
        self.apercu = QGraphicsPathItem(path, it)
        self.apercu.setPen(pen)
        self.apercu.setBrush(brosse)
        self.apercu.setZValue(30)
        self.fin = b

    def mouseReleaseEvent(self, e):
        self._main, self._reste = None, QPointF()
        super().mouseReleaseEvent(e)
        if self._prise:
            (_, _, n, p), self._prise = self._prise, None
            self.viewport().setCursor(Qt.OpenHandCursor)
            if n is not None:
                try:
                    self._champ(n, p) or self._annot(n, p, e.globalPosition().toPoint())
                except m.Refus as x:
                    self.f.alerte(str(x))
            return
        if self.debut is None:
            return
        (n, a), b = self.debut, getattr(self, "fin", None)
        self.debut = self.fin = None
        o = self.outil
        if o.startswith("f_"):
            c = b or a
            self.effacer_apercu()
            r = (min(a.x(), c.x()), min(a.y(), c.y()), max(a.x(), c.x()), max(a.y(), c.y()))
            if r[2] - r[0] < 8 or r[3] - r[1] < 8:
                for ch in self.o.champs(n):
                    if ch["rect"].contains((a.x(), a.y())):
                        return self.f.menu_champ(n, ch, e.globalPosition().toPoint())
                if o != "f_case":
                    return self.info.emit("Glisse pour tracer le champ. Clique sur un champ existant pour le renommer ou le supprimer.")
                r = (a.x() - 8, a.y() - 8, a.x() + 8, a.y() + 8)
            elif o == "f_case":
                k = min(r[2] - r[0], r[3] - r[1])
                r = (r[0], r[1], r[0] + k, r[1] + k)
            return self.f.nouveau_champ(n, o, r)
        if o == "main":
            if self.selection:
                self.info.emit("Texte sélectionné. Ctrl+C pour le copier.")
            return
        if b is None or self.apercu is None:
            return
        r = (min(a.x(), b.x()), min(a.y(), b.y()), max(a.x(), b.x()), max(a.y(), b.y()))
        grand = r[2] - r[0] > 5 and r[3] - r[1] > 5
        if o != "recadrer":
            self.effacer_apercu()
        if o in ("surligner", "souligner", "barrer"):
            if self.rects:
                self._annoter(n, o, self.rects)
            else:
                self.info.emit("Aucun texte ici. Si la page est une image scannée, utilise le rectangle ou le crayon.")
        elif o == "encre":
            if len(self.traits) > 1:
                self._annoter(n, o, [[(q.x(), q.y()) for q in self.traits]])
        elif o in ("trait", "fleche"):
            if (a - b).manhattanLength() > 5:
                self._annoter(n, o, ((a.x(), a.y()), (b.x(), b.y())))
        elif o in ("rectangle", "ellipse"):
            if grand:
                self._annoter(n, o, r)
        elif o == "zone":
            if grand:
                t = self.f.demander_texte("Zone de texte", "")
                if t:
                    self._annoter(n, o, r, t)
        elif o == "caviarder":
            if grand and self.f.confirmer("Effacer définitivement cette zone ?", "Le texte et l'image sous la zone seront supprimés du "
                                          "PDF, pas seulement cachés. Tu peux encore annuler tant que le fichier n'est pas fermé.", "Effacer"):
                self.o.agir(m.caviarder, n, [r], pages=[n])
        elif o == "recadrer":
            if grand:
                it = self.items_p[n]
                self.f.panneau.marges_depuis(r[0], r[1], it.w - r[2], it.h - r[3])
            else:
                self.effacer_apercu()

    def montrer_recadrage(self, marges):
        self.effacer_apercu()
        if self.outil != "recadrer" or not self.items_p or not any(marges):
            return
        it = self.items_p[self.courante]
        g, h, d, b = marges
        ext, inte = QPainterPath(), QPainterPath()
        ext.addRect(QRectF(0, 0, it.w, it.h))
        r = QRectF(g, h, it.w - g - d, it.h - h - b)
        if r.width() > 0 and r.height() > 0:
            inte.addRect(r)
        self.apercu = QGraphicsPathItem(ext.subtracted(inte), it)
        self.apercu.setBrush(QColor(20, 35, 65, 120))
        pen = QPen(BLEU, 1.5)
        pen.setCosmetic(True)
        self.apercu.setPen(pen)
        self.apercu.setZValue(30)

    def _annoter(self, n, genre, geo, texte=""):
        s = self.f.panneau.style
        self.o.agir(m.annoter, n, genre, geo, couleur=s["couleur"], epaisseur=s["epaisseur"], texte=texte,
                    auteur=self.f.auteur(), opacite=s["opacite"], taille=s["taille"], pages=[n], commentaires=True)

    def _survol(self, pos):
        self._effacer(self.survols)
        if self.editeur is not None or self.outil not in ("editer", "main", "deplacer") and not self.outil.startswith("f_"):
            return
        n, p = self.lieu(pos)
        if n is None:
            return
        if self.outil == "editer":
            for l in self.o.lignes(n):
                if l["vue"].contains((p.x(), p.y())):
                    self.survols.append(self._rect_item(n, l["vue"] + (-2, -1, 2, 1), "#1F4E9E", QColor(31, 78, 158, 25)))
                    return
            for r, _ in self.o.images(n):
                if r.contains((p.x(), p.y())):
                    self.survols.append(self._rect_item(n, r, "#E39A1C", None, Qt.DashLine))
                    return
        else:
            sur = False
            for c in self.o.champs(n):
                self.survols.append(self._rect_item(n, c["rect"], "none", QColor(31, 78, 158, 35)))
                sur |= c["rect"].contains((p.x(), p.y()))
            self.viewport().setCursor(Qt.PointingHandCursor if sur else self.CURSEURS.get(self.outil, Qt.CrossCursor))

    # -- modifier l'existant
    def _editer(self, n, p, glob):
        for l in self.o.lignes(n):
            if l["vue"].contains((p.x(), p.y())):
                s = {k: l[k] for k in ("taille", "couleur", "famille", "gras", "italique")}
                self.f.panneau.charger_style(s)
                s0 = dict(s)
                if l["mixte"]:
                    self.info.emit("Cette ligne mélange plusieurs styles : si tu la modifies, elle prendra le style principal.")

                def fini(t, dec, s):
                    change = {k: s[k] for k in s0 if (abs(s[k] - s0[k]) > .06 if k == "taille" else s[k] != s0[k])}
                    if t != l["texte"].rstrip() or change or dec != (0, 0):
                        self.o.agir(m.remplacer_ligne, n, l, t, decalage=dec, pages=[n], **change)
                self.ouvrir_editeur(n, l["vue"].x0, l["vue"].y0, l["texte"].rstrip(), s, fini, l["vue"])
                return
        for r, _ in reversed(self.o.images(n)):
            if r.contains((p.x(), p.y())):
                self._effacer(self.survols)
                cadre = self._rect_item(n, r, "#E39A1C")
                menu = QMenu(self)
                a = menu.addAction("Remplacer l'image…")
                b = menu.addAction("Supprimer l'image")
                ch = menu.exec(glob)
                self.sc.removeItem(cadre)
                if ch == b:
                    self.o.agir(m.supprimer_image, n, r, pages=[n])
                elif ch == a:
                    im = self.f.choisir_image()
                    if im:
                        self.o.agir(m.remplacer_image, n, r, im[1], pages=[n])
                return
        self.info.emit("Clique sur une ligne de texte ou une image. Une page scannée n'a pas de texte modifiable.")

    def ouvrir_editeur(self, n, x, y, texte, style, fini, cadre=None):
        self._effacer(self.survols)
        ed = QLineEdit(texte)
        self.ed_page, self.ed_fini, self.ed_dec, self.ed_cadre = n, fini, [0.0, 0.0], cadre
        self.editeur = self.sc.addWidget(ed)
        self.editeur.setZValue(55)
        it = self.items_p[n]
        self.ed_base = QPointF(it.x() + x, it.y() + y)
        self.poignee = Poignee(self)
        self.sc.addItem(self.poignee)
        ed.textChanged.connect(lambda *_: self.styler_editeur())
        ed.returnPressed.connect(lambda: QTimer.singleShot(0, self.valider))
        self.f.panneau.charger_style(style)
        self.styler_editeur()
        ed.setFocus()
        self.editeur.setFocus()

    def styler_editeur(self):
        if self.editeur is None:
            return
        s, ed = self.f.panneau.style, self.editeur.widget()
        f = QFont({"sans": "Arial", "serif": "Times New Roman", "mono": "Courier New"}[s["famille"]])
        f.setPixelSize(max(4, round(s["taille"])))
        f.setBold(s["gras"])
        f.setItalic(s["italique"])
        ed.setFont(f)
        c = QColor.fromRgbF(*s["couleur"])
        if c.lightness() > 225:
            fond = "#6B778C"
        else:
            fond = "#FFFFFF"
        ed.setStyleSheet(f"QLineEdit{{border:none;padding:0;margin:0;min-height:0;border-radius:0;background:{fond};color:{c.name()};"
                         f"font-family:'{f.family()}';font-size:{f.pixelSize()}px;font-weight:{700 if s['gras'] else 400};"
                         f"font-style:{'italic' if s['italique'] else 'normal'};}}")
        larg = ed.fontMetrics().horizontalAdvance(ed.text() + "MM") + 4
        if self.ed_cadre is not None:
            larg = max(larg, self.ed_cadre.width + 4)
        haut = max(s["taille"] * 1.35, self.ed_cadre.height if self.ed_cadre is not None else 0)
        self.editeur.setGeometry(QRectF(self.ed_base.x() + self.ed_dec[0], self.ed_base.y() + self.ed_dec[1], larg, haut))
        self._placer_poignee()

    def _placer_poignee(self):
        if self.editeur is not None:
            g, u = self.editeur.geometry(), 1 / self.zoom
            self.poignee.setRect(QRectF(g.x(), g.y() - 9 * u, max(g.width(), 40 * u), 8 * u))
        if self.flottant is not None:
            self.flottant.prepareGeometryChange()

    def bouger_editeur(self, d):
        self.ed_dec[0] += d.x()
        self.ed_dec[1] += d.y()
        self.styler_editeur()

    def deposer(self, image, octets, largeur=180):
        """Pose une image à ajuster au milieu de ce qui est affiché."""
        self.valider()
        it = self.items_p[self.courante]
        self.flottant = Flottant(self, image, octets, min(largeur, it.w * .8, it.h * .8 * image.width() / max(1, image.height())))
        c = self.mapToScene(self.viewport().rect().center())
        self.sc.addItem(self.flottant)
        self.flottant.setPos(it.x() + (it.w - self.flottant.w) / 2,
                             max(it.y(), min(it.y() + it.h - self.flottant.h, c.y() - self.flottant.h / 2)))
        self.info.emit("Place l'image, tire le coin pour l'agrandir, puis valide avec le bouton vert.")

    def valider(self):
        if self.editeur is not None:
            ed, fini, dec = self.editeur, self.ed_fini, tuple(self.ed_dec)
            t = ed.widget().text()
            self.abandonner()
            fini(t, dec, dict(self.f.panneau.style))
        if self.flottant is not None:
            f = self.flottant
            c = f.sceneBoundingRect().center()
            c = f.mapToScene(QPointF(f.w / 2, f.h / 2))
            it = min(self.items_p, key=lambda i: max(i.y() - c.y(), c.y() - i.y() - i.h, 0))
            x, y = f.x() - it.x(), f.y() - it.y()
            self.abandonner()
            self.o.agir(m.placer_image, it.n, (x, y, x + f.w, y + f.h), f.octets, pages=[it.n])

    def abandonner(self):
        for nom in ("editeur", "poignee", "flottant"):
            i = getattr(self, nom, None)
            setattr(self, nom, None)
            if i is not None and i.scene():
                i.hide()
                self.sc.removeItem(i)
                if nom == "editeur":
                    i.deleteLater()

    # -- formulaires, marques, commentaires
    def _champ(self, n, p):
        for c in self.o.champs(n):
            if not c["rect"].contains((p.x(), p.y())):
                continue
            if c["bloque"]:
                self.info.emit("Ce champ est verrouillé par l'auteur du formulaire.")
                return True
            g, x = c["genre"], c["xref"]
            rempl = lambda v: self.o.agir(m.remplir, n, x, v, pages=None)
            if g == mu.PDF_WIDGET_TYPE_CHECKBOX:
                rempl(c["valeur"] in (False, "Off", "", None))
            elif g == mu.PDF_WIDGET_TYPE_RADIOBUTTON:
                rempl(True)
            elif g in (mu.PDF_WIDGET_TYPE_COMBOBOX, mu.PDF_WIDGET_TYPE_LISTBOX):
                menu = QMenu(self)
                for ch in c["choix"]:
                    v, lib = (ch[0], ch[1]) if isinstance(ch, (tuple, list)) else (ch, ch)
                    menu.addAction(lib).setData(v)
                r = c["rect"]
                it = self.items_p[n]
                a = menu.exec(self.viewport().mapToGlobal(self.mapFromScene(it.x() + r.x0, it.y() + r.y1)))
                if a:
                    rempl(a.data())
            elif g == mu.PDF_WIDGET_TYPE_TEXT:
                if c["multi"]:
                    t = self.f.demander_texte(c["nom"] or "Remplir", c["valeur"] or "", vide=True)
                    if t is not None:
                        rempl(t)
                else:
                    r = c["rect"]
                    s = dict(self.f.panneau.style, taille=max(8, min(14, r.height * .6)), couleur=(0, 0, 0), famille="sans",
                             gras=False, italique=False)
                    self.ouvrir_editeur(n, r.x0, r.y0, str(c["valeur"] or ""), s,
                                        lambda t, dec, s: rempl(t) if t != (c["valeur"] or "") else None, r)
                    self.poignee.hide()
            else:
                self.info.emit("Pour signer, utilise Remplir et signer > Signature.")
            return True
        return False

    def _annot(self, n, p, glob):
        for c in reversed([c for c in self.o.commentaires() if c["page"] == n]):
            if (c["rect"] + (-3, -3, 3, 3)).contains((p.x(), p.y())):
                cadre = self._rect_item(n, c["rect"] + (-3, -3, 3, 3), "#1F4E9E", None, Qt.DashLine)
                menu = QMenu(self)
                if c["texte"]:
                    t = menu.addAction(c["texte"][:90])
                    t.setEnabled(False)
                    menu.addSeparator()
                a = menu.addAction("Modifier le commentaire…")
                b = menu.addAction("Supprimer")
                ch = menu.exec(glob)
                self.sc.removeItem(cadre)
                if ch == a:
                    self.o.editer_commentaire(c)
                elif ch == b:
                    self.o.agir(m.modifier_annot, n, c["xref"], supprimer=True, pages=[n], commentaires=True)
                return True
        return False

    def _marque(self, n, p, o):
        s = self.f.panneau.style
        if o == "date":
            from datetime import date
            t = s["taille"]
            self.o.agir(m.ajouter_texte, n, (p.x(), p.y() - t / 2), date.today().strftime("%d/%m/%Y"), t, s["couleur"], pages=[n])
            return
        self.o.agir(marque, n, (p.x(), p.y()), o, s["taille"], s["couleur"], pages=[n])

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.abandonner()
            self.effacer_apercu()
            self.f.reposer()
            return
        if self.flottant is not None and e.key() in (Qt.Key_Return, Qt.Key_Enter):
            return self.valider()
        super().keyPressEvent(e)

    # ------------------------------------------------------------ recherche
    def montrer_trouves(self, res, actif):
        self._effacer(self.trouves)
        for i, (n, r) in enumerate(res[:2000]):
            self.trouves.append(self._rect_item(n, r, "none", QColor(240, 150, 20, 150) if i == actif else QColor(255, 220, 60, 90)))
        if res:
            self.aller(*res[actif])


def marque(doc, n, centre, genre, taille, couleur):
    page = doc[n]
    t = taille * .45
    x, y = centre
    traits = [[(x - t, y), (x - t * .25, y + t * .8), (x + t, y - t * .8)]] if genre == "coche" else \
        [[(x - t, y - t), (x + t, y + t)], [(x + t, y - t), (x - t, y + t)]]
    pts = [[m.vers_pdf(page, p) for p in l] for l in traits]
    forme = page.new_shape()
    for l in pts:
        forme.draw_polyline(l)
        forme.finish(color=couleur, width=max(1, taille / 9), lineCap=1, lineJoin=1, closePath=False)
    forme.commit()


# ==================================================================== vignettes
class Vignettes(QListWidget):
    """Liste des pages (colonne ou grille), avec glisser-déposer pour changer l'ordre."""
    deplacer = Signal(list, int)

    def __init__(self, onglet, taille=120, grille=False):
        super().__init__()
        self.o, self.t = onglet, taille
        self.setViewMode(QListView.IconMode if grille else QListView.ListMode)
        self.setFlow(QListView.LeftToRight if grille else QListView.TopToBottom)
        self.setMovement(QListView.Static)
        self.setResizeMode(QListView.Adjust)
        self.setSelectionMode(QListWidget.ExtendedSelection)
        self.setSpacing(8 if grille else 3)
        self.setIconSize(QSize(taille, int(taille * 1.3)))
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDragDropMode(QListWidget.DragDrop)
        self.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.setObjectName("grille" if grille else "vignettes")
        self.grille, self.cible = grille, None
        self.minuteur = QTimer(self, singleShot=True, interval=30, timeout=self._rendre)
        self.verticalScrollBar().valueChanged.connect(lambda *_: self.minuteur.start())
        self.faits = set()

    def construire(self, choisir=None):
        v = self.verticalScrollBar().value()
        self.blockSignals(True)
        self.clear()
        self.faits.clear()
        vide = QPixmap(self.iconSize())
        vide.fill(Qt.transparent)
        ic = QIcon(vide)
        for n in range(self.o.d.doc.page_count):
            it = QListWidgetItem(ic, str(n + 1))
            it.setTextAlignment(Qt.AlignCenter)
            it.setSizeHint(QSize(self.t + 20, int(self.t * 1.3) + 28))
            self.addItem(it)
        self.blockSignals(False)
        for n in choisir or []:
            if n < self.count():
                self.item(n).setSelected(True)
        self.verticalScrollBar().setValue(v)
        self.minuteur.start()

    def rafraichir(self, n):
        self.faits.discard(n)
        self.minuteur.start()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.minuteur.start()

    def showEvent(self, e):
        super().showEvent(e)
        self.minuteur.start()

    def _rendre(self):
        if not self.isVisible():
            return
        vis = self.viewport().rect().adjusted(0, -200, 0, 200)
        faits = 0
        for n in range(self.count()):
            if n in self.faits or n >= self.o.d.doc.page_count or not self.visualItemRect(self.item(n)).intersects(vis):
                continue
            try:
                r = self.o.d.doc[n].rect
                dpr = self.devicePixelRatioF()
                w, h = self.iconSize().width() * dpr, self.iconSize().height() * dpr
                im = image_page(self.o.d.doc[n], min((w - 6) / r.width, (h - 6) / r.height))
                fond = QPixmap(int(w), int(h))
                fond.fill(Qt.transparent)
                p = QPainter(fond)
                x, y = (w - im.width()) / 2, (h - im.height()) / 2
                p.drawImage(QPointF(x, y), im)
                p.setPen(QColor("#B9C2D0"))
                p.drawRect(QRectF(x - 1, y - 1, im.width() + 1, im.height() + 1))
                p.end()
                fond.setDevicePixelRatio(dpr)
                ic = QIcon()
                ic.addPixmap(fond, QIcon.Normal)
                ic.addPixmap(fond, QIcon.Selected)
                self.item(n).setIcon(ic)
            except Exception:
                pass
            self.faits.add(n)
            faits += 1
            if faits >= 4:      # par petits paquets pour rester fluide
                self.minuteur.start()
                return

    def choisies(self):
        return sorted(self.row(i) for i in self.selectedItems())

    # -- glisser-déposer
    def startDrag(self, actions):
        if self.o.d.lecture_seule or not self.choisies():
            return
        d = QDrag(self)
        mime = QMimeData()
        mime.setData("application/x-pdfvip-pages", str(id(self.o)).encode())
        d.setMimeData(mime)
        pm = self.selectedItems()[0].icon().pixmap(70, 90)
        d.setPixmap(pm)
        d.exec(Qt.MoveAction)

    def _ici(self, e):
        return bytes(e.mimeData().data("application/x-pdfvip-pages")).decode() == str(id(self.o))

    def dragEnterEvent(self, e):
        e.accept() if self._ici(e) else e.ignore()

    def dragMoveEvent(self, e):
        if not self._ici(e):
            return e.ignore()
        e.setDropAction(Qt.MoveAction)
        e.accept()
        p = e.position().toPoint()
        self.cible = self.position(p)
        h = self.viewport().height()
        if p.y() < 40 or p.y() > h - 40:
            b = self.verticalScrollBar()
            b.setValue(b.value() + (-25 if p.y() < 40 else 25))
        self.viewport().update()

    def position(self, p):
        """Numéro devant lequel la page serait déposée."""
        i = self.indexAt(p)
        if not i.isValid():
            for n in range(self.count()):       # le premier élément situé après le point
                r = self.visualItemRect(self.item(n))
                if r.top() > p.y() or (self.grille and r.top() <= p.y() <= r.bottom() and r.left() > p.x()):
                    return n
            return self.count()
        r = self.visualRect(i)
        apres = p.x() > r.center().x() if self.grille else p.y() > r.center().y()
        return i.row() + (1 if apres else 0)

    def dragLeaveEvent(self, e):
        self.cible = None
        self.viewport().update()

    def dropEvent(self, e):
        c, self.cible = self.cible, None
        self.viewport().update()
        if self._ici(e) and c is not None:
            e.setDropAction(Qt.CopyAction)      # évite que Qt supprime lui-même les éléments
            e.accept()
            pages = self.choisies()
            QTimer.singleShot(0, lambda: self.deplacer.emit(pages, c))

    def paintEvent(self, e):
        super().paintEvent(e)
        if self.cible is not None and self.count():
            fin = self.cible >= self.count()
            r = self.visualItemRect(self.item(self.count() - 1 if fin else self.cible))
            p = QPainter(self.viewport())
            p.setPen(QPen(QColor(C["bord_actif"]), 3))
            if self.grille:
                x = r.right() + 4 if fin else r.left() - 4
                p.drawLine(x, r.top(), x, r.bottom())
            else:
                y = r.bottom() + 1 if fin else r.top() - 1
                p.drawLine(r.left() + 6, y, r.right() - 6, y)

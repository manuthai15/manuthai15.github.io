"""Impression : mise en page des feuilles, aperçu et fenêtre de réglages."""
import pymupdf as mu
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPageLayout, QPageSize, QPainter, QPen
from PySide6.QtPrintSupport import QPrinter, QPrinterInfo
from PySide6.QtWidgets import *  # noqa

import moteur as m
import themes

MM = 72 / 25.4
CARTE = (85.6 * MM, 54 * MM)
GRILLES = {1: (1, 1), 2: (1, 2), 4: (2, 2), 6: (2, 3), 9: (3, 3)}
PAPIERS = (("A4", QPageSize.A4), ("A3", QPageSize.A3), ("A5", QPageSize.A5), ("A6", QPageSize.A6), ("Lettre US", QPageSize.Letter))
DEFAUTS = dict(taille="ajuster", echelle=100, largeur=8.5, zone=None, orientation="auto", par_feuille=1, gris=False, traits=False, haut=False, dpi=300)


def geometrie(pr, paysage):
    """Taille de la feuille et zone que l'imprimante sait couvrir, en points."""
    pr.setFullPage(False)
    pr.setPageOrientation(QPageLayout.Landscape if paysage else QPageLayout.Portrait)
    l = pr.pageLayout()
    f, z = l.fullRect(QPageLayout.Point), l.paintRect(QPageLayout.Point)
    return QRectF(f), QRectF(z)


def source(page, zone):
    """La partie de la page à imprimer (zone = fractions x0, y0, x1, y1)."""
    r = page.rect
    if not zone:
        return mu.Rect(r)
    return mu.Rect(r.x0 + zone[0] * r.width, r.y0 + zone[1] * r.height, r.x0 + zone[2] * r.width, r.y0 + zone[3] * r.height)


def facteur(s, case, o):
    """Agrandissement appliqué au contenu : 1 = taille réelle."""
    t = o["taille"]
    if t == "reelle":
        return 1
    if t == "echelle":
        return o["echelle"] / 100
    if t == "largeur":
        return o["largeur"] * 10 * MM / s.width
    if t == "carte":
        a, b = CARTE if s.width >= s.height else CARTE[::-1]
        return min(a / s.width, b / s.height)
    return min(case.width() / s.width, case.height() / s.height)


def cases(zone, n, paysage):
    c, l = GRILLES[n]
    if paysage:
        c, l = l, c
    e = 8 if n > 1 else 0
    w, h = (zone.width() - e * (c - 1)) / c, (zone.height() - e * (l - 1)) / l
    return [QRectF(zone.x() + (i % c) * (w + e), zone.y() + (i // c) * (h + e), w, h) for i in range(n)]


def composer(doc, geo, groupe, o):
    """Place les pages d'une feuille. Renvoie (paysage, [(page, source, destination)], deborde)."""
    essais = []
    for paysage in (False, True):
        if o["orientation"] != "auto" and paysage != (o["orientation"] == "paysage"):
            continue
        feuille, zone = geo[paysage]
        n = o["par_feuille"]
        # à taille imposée, on vise le milieu de la feuille entière : une page A4 tombe pile sur une feuille A4
        place = zone if o["taille"] == "ajuster" or n > 1 else feuille
        poses, deborde, force = [], False, 1e9
        for i, c in zip(groupe, cases(place, n, paysage)):
            s = source(doc[i], o["zone"])
            k = facteur(s, c, o)
            w, h = s.width * k, s.height * k
            x, y = c.x() + (c.width() - w) / 2, c.y() + (c.height() - h) / 2
            if o["haut"]:
                x, y = max(c.x(), zone.x()), max(c.y(), zone.y())
            d = QRectF(x, y, w, h)
            poses.append((i, s, d))
            deborde |= w > c.width() + 1.5 or h > c.height() + 1.5
            force = min(force, k)
        essais.append(((deborde, -round(force, 3) if o["taille"] == "ajuster" else 0), paysage, poses, deborde))
    return min(essais, key=lambda e: e[0])[1:]


def image_zone(page, s, k, gris):
    k = min(k, (36e6 / max(1, s.width * s.height)) ** .5)
    px = page.get_pixmap(matrix=mu.Matrix(k, k), clip=s, alpha=False, colorspace=mu.csGRAY if gris else mu.csRGB)
    return QImage(px.samples, px.width, px.height, px.stride, QImage.Format_Grayscale8 if gris else QImage.Format_RGB888).copy()


def peindre(p, doc, poses, o, u, finesse, cache=None):
    """Dessine une feuille ; u = points de l'appareil par point typographique, finesse = détail des images."""
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    for i, s, d in poses:
        k = d.width() / s.width * finesse
        cle = (i, tuple(s), round(k, 2), o["gris"])
        im = cache.get(cle) if cache is not None else None
        if im is None:
            im = image_zone(doc[i], s, k, o["gris"])
            if cache is not None:
                if len(cache) > 30:
                    cache.clear()
                cache[cle] = im
        r = QRectF(d.x() * u, d.y() * u, d.width() * u, d.height() * u)
        p.drawImage(r, im)
        if o["traits"]:
            p.setPen(QPen(QColor("#8a8a8a"), max(1, .5 * u), Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(r)


def feuilles(pages, n):
    pages = list(pages)
    return [pages[i:i + n] for i in range(0, len(pages), n)]


def imprimer_pages(doc, pr, pages, options=None):
    o = dict(DEFAUTS, **(options or {}))
    geo = [geometrie(pr, False), geometrie(pr, True)]
    lot = feuilles(pages, o["par_feuille"])
    if not lot:
        return
    n = pr.copyCount()
    if n > 1 and not pr.supportsMultipleCopies():     # l'imprimante ne sait pas répéter : on répète nous-mêmes
        lot = lot * n if pr.collateCopies() else [g for g in lot for _ in range(n)]
        pr.setCopyCount(1)
    pr.setFullPage(True)
    p = None
    try:
        for g in lot:
            paysage, poses, _ = composer(doc, geo, g, o)
            pr.setPageOrientation(QPageLayout.Landscape if paysage else QPageLayout.Portrait)
            if p is None:
                p = QPainter()
                if not p.begin(pr):
                    p = None
                    raise RuntimeError("imprimante indisponible")
            elif not pr.newPage():
                raise RuntimeError("l'imprimante a refusé une page")
            peindre(p, doc, poses, o, pr.resolution() / 72, min(pr.resolution(), o["dpi"]) / 72)
    finally:
        if p:
            p.end()
        pr.setFullPage(False)
        pr.setCopyCount(n)


class Apercu(QWidget):
    """Montre la feuille telle qu'elle sortira ; en mode zone, montre la page pour y tracer un cadre."""
    def __init__(self, b):
        super().__init__()
        self.b, self.zone, self.a, self.z, self.cache = b, False, None, None, {}
        self.setMinimumSize(330, 420)

    def cadre(self, w, h):
        k = min((self.width() - 24) / w, (self.height() - 24) / h)
        return QRectF((self.width() - w * k) / 2, (self.height() - h * k) / 2, w * k, h * k), k

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(themes.C["toile"]))
        b, doc, u = self.b, self.b.doc, self.devicePixelRatioF()
        if self.zone:
            r = doc[b.page_zone()].rect
            f, k = self.cadre(r.width, r.height)
            p.fillRect(f, Qt.white)
            p.drawImage(f, image_zone(doc[b.page_zone()], r, k * u, False))
            z = self.z
            if z:
                c = QRectF(f.x() + z[0] * f.width(), f.y() + z[1] * f.height(), (z[2] - z[0]) * f.width(), (z[3] - z[1]) * f.height())
                p.fillRect(c, QColor(60, 130, 240, 50))
                p.setPen(QPen(QColor("#2F6FE0"), 2))
                p.drawRect(c)
            return
        if not b.lot:
            p.setPen(QColor(themes.C["texte2"]))
            p.drawText(self.rect(), Qt.AlignCenter, "Aucune page à imprimer")
            return
        paysage, poses, _ = b.composition()
        w, h = b.geo[paysage][0].width(), b.geo[paysage][0].height()
        f, k = self.cadre(w, h)
        p.fillRect(f.translated(3, 3), QColor(0, 0, 0, 40))
        p.fillRect(f, Qt.white)
        p.setClipRect(f)
        p.translate(f.topLeft())
        peindre(p, doc, poses, b.options(), k, k * u, self.cache)

    def fraction(self, pos):
        r = self.b.doc[self.b.page_zone()].rect
        f, _ = self.cadre(r.width, r.height)
        return min(1, max(0, (pos.x() - f.x()) / f.width())), min(1, max(0, (pos.y() - f.y()) / f.height()))

    def mousePressEvent(self, e):
        if self.zone and e.button() == Qt.LeftButton:
            self.a, self.z = self.fraction(e.position()), None

    def mouseMoveEvent(self, e):
        if self.zone and self.a:
            x, y = self.fraction(e.position())
            self.z = (min(x, self.a[0]), min(y, self.a[1]), max(x, self.a[0]), max(y, self.a[1]))
            self.update()

    def mouseReleaseEvent(self, e):
        if self.zone and self.a:
            self.mouseMoveEvent(e)
            z, self.a = self.z, None
            if z and z[2] - z[0] > .02 and z[3] - z[1] > .02:
                self.b.zone_choisie(z)


def fabrique(Boite):
    class BoiteImpression(Boite):
        PDF = "\0pdf"

        def __init__(self, f, doc, courante=0, nb_fichiers=0):
            super().__init__(f, "Imprimer", "Imprimer", 860)
            self.doc, self.courante, self.nb, self.zone, self.rang = doc, courante, nb_fichiers, None, 0
            self.pr, self.geo, self.lot, self.systeme, self.pret = None, None, [], False, False
            self.setMinimumHeight(600)
            h = QHBoxLayout()
            h.setSpacing(18)
            self.lay.addLayout(h, 1)
            g = QFormLayout()
            g.setVerticalSpacing(9)
            h.addLayout(g)

            def liste(*choix):
                c = QComboBox()
                for t, v in choix:
                    c.addItem(t, v)
                return c

            def rangee(*W):
                x = QHBoxLayout()
                x.setContentsMargins(0, 0, 0, 0)
                x.setSpacing(8)
                for w in W:
                    x.addWidget(w)
                x.addStretch(1)
                return x
            self.imp = liste(*[(n, n) for n in QPrinterInfo.availablePrinterNames()])
            if not nb_fichiers:
                self.imp.addItem("Enregistrer dans un fichier PDF…", self.PDF)
            self.imp.setMaximumWidth(330)
            i = self.imp.findData(QPrinterInfo.defaultPrinterName())
            self.imp.setCurrentIndex(max(0, i))
            g.addRow("Imprimante", self.imp)
            self.n = QSpinBox(minimum=1, maximum=999)
            self.ass = QCheckBox("Exemplaires triés", checked=True)
            g.addRow("Exemplaires", rangee(self.n, self.ass))
            self.quoi = liste(("Toutes les pages", "tout"), ("La page affichée", "ici"), ("Pages au choix", "choix"), ("Pages impaires", "impaires"), ("Pages paires", "paires"))
            self.plage = QLineEdit(placeholderText="Exemple : 1-5, 8")
            self.plage.textEdited.connect(lambda: self.quoi.setCurrentIndex(self.quoi.findData("choix")))
            self.inv = QCheckBox("Commencer par la fin")
            if nb_fichiers:
                self.texte(f"Ces réglages serviront pour les {nb_fichiers} fichier(s). L'aperçu montre le premier.")
            else:
                g.addRow("Pages", rangee(self.quoi, self.plage))
            g.addRow("", self.inv)
            self.taille = liste(("Ajuster à la feuille", "ajuster"), ("Taille réelle (100 %)", "reelle"), ("Carte bancaire (8,5 × 5,4 cm)", "carte"), ("Largeur au choix", "largeur"), ("Échelle au choix", "echelle"))
            self.larg = QDoubleSpinBox(minimum=1, maximum=42, value=8.5, singleStep=.5, decimals=1, suffix=" cm")
            self.ech = QSpinBox(minimum=5, maximum=400, value=100, suffix=" %")
            g.addRow("Taille", rangee(self.taille, self.larg, self.ech))
            self.bz, self.tout = QPushButton("Choisir une partie de la page"), QPushButton("Toute la page")
            self.bz.setCheckable(True)
            self.bz.toggled.connect(self.mode_zone)
            self.tout.clicked.connect(lambda: self.zone_choisie(None))
            g.addRow("Zone", rangee(self.bz, self.tout))
            self.traits, self.haut = QCheckBox("Traits de découpe"), QCheckBox("En haut à gauche")
            g.addRow("", rangee(self.traits, self.haut))
            self.pf = liste(*[(f"{k} page{'s' if k > 1 else ''} par feuille", k) for k in GRILLES])
            g.addRow("Disposition", self.pf)
            self.pap = QComboBox()
            self.ori = liste(("Automatique", "auto"), ("Portrait", "portrait"), ("Paysage", "paysage"))
            g.addRow("Papier", rangee(self.pap, self.ori))
            self.coul = liste(("Couleur", False), ("Noir et blanc", True))
            self.qual = liste(("Qualité normale", 300), ("Haute qualité", 600), ("Brouillon", 150))
            g.addRow("Impression", rangee(self.coul, self.qual))
            self.rv = liste(("Une seule face", QPrinter.DuplexNone), ("Recto verso (bord long)", QPrinter.DuplexLongSide), ("Recto verso (bord court)", QPrinter.DuplexShortSide))
            g.addRow("Faces", self.rv)
            autre = QPushButton("Fenêtre de Windows…", toolTip="Imprime en passant par la fenêtre d'impression de Windows, avec la même mise en page")
            autre.clicked.connect(self.par_windows)
            self.autre = autre
            g.addRow("", rangee(autre))
            d = QVBoxLayout()
            h.addLayout(d, 1)
            self.ap = Apercu(self)
            d.addWidget(self.ap, 1)
            nav = QHBoxLayout()
            self.prec, self.suiv, self.info = QPushButton("‹"), QPushButton("›"), QLabel(alignment=Qt.AlignCenter)
            self.prec.clicked.connect(lambda: self.aller(-1))
            self.suiv.clicked.connect(lambda: self.aller(1))
            for w, e in ((self.prec, 0), (self.info, 1), (self.suiv, 0)):
                nav.addWidget(w, e)
            d.addLayout(nav)
            self.avis = QLabel("", wordWrap=True, objectName="aide")
            self.avis.setMinimumHeight(36)
            d.addWidget(self.avis)
            for c in (self.quoi, self.taille, self.pf, self.ori, self.coul, self.qual, self.rv):
                c.currentIndexChanged.connect(self.maj)
            self.taille.currentIndexChanged.connect(self.taille_changee)
            self.pap.currentIndexChanged.connect(self.papier)
            self.imp.currentIndexChanged.connect(self.imprimante)
            for c in (self.inv, self.traits, self.haut):
                c.toggled.connect(self.maj)
            for c in (self.larg, self.ech):
                c.valueChanged.connect(self.maj)
            self.plage.textChanged.connect(self.maj)
            self.pret = True
            self.imprimante()

        # ---- réglages
        @property
        def en_pdf(self):
            return self.imp.currentData() in (None, self.PDF)

        def imprimante(self, *_):
            self.pr = QPrinter(QPrinter.HighResolution)
            info = QPrinterInfo()
            if self.en_pdf:
                self.pr.setOutputFormat(QPrinter.PdfFormat)
                self.pr.setResolution(600)
            else:
                self.pr.setPrinterName(self.imp.currentData())
                info = QPrinterInfo.printerInfo(self.imp.currentData())
            defaut = info.defaultPageSize() if not info.isNull() else QPageSize(QPageSize.A4)
            if not defaut.isValid():
                defaut = QPageSize(QPageSize.A4)
            connus = [s.id() for s in info.supportedPageSizes()] if not info.isNull() else []
            self.pap.blockSignals(True)
            self.pap.clear()
            for t, i in PAPIERS:
                if not connus or i in connus:
                    self.pap.addItem(t, QPageSize(i))
            j = next((k for k in range(self.pap.count()) if self.pap.itemData(k).id() == defaut.id()), -1)
            if j < 0:
                self.pap.insertItem(0, defaut.name(), defaut)
                j = 0
            self.pap.setCurrentIndex(j)
            self.pap.blockSignals(False)
            modes = info.supportedDuplexModes() if not info.isNull() else []
            self.rv.setEnabled(not self.en_pdf and any(x != QPrinter.DuplexNone for x in modes))
            if not self.rv.isEnabled():
                self.rv.setCurrentIndex(0)
            for w in (self.n, self.ass, self.autre):
                w.setEnabled(not self.en_pdf)
            self.ok.setText("Enregistrer" if self.en_pdf else "Imprimer")
            self.papier()

        def papier(self, *_):
            self.pr.setPageSize(self.pap.currentData())
            self.geo = [geometrie(self.pr, False), geometrie(self.pr, True)]
            self.maj()

        def par_windows(self):
            self.systeme = True
            self.valider()
            self.systeme = self.result() == QDialog.Accepted

        def taille_changee(self, *_):
            if self.taille.currentData() in ("carte", "largeur"):
                self.traits.setChecked(True)

        def options(self):
            return dict(taille=self.taille.currentData(), echelle=self.ech.value(), largeur=self.larg.value(), zone=self.zone, orientation=self.ori.currentData(), par_feuille=self.pf.currentData(),
                        gris=self.coul.currentData(), traits=self.traits.isChecked(), haut=self.haut.isChecked(), dpi=self.qual.currentData())

        def pages(self, total=None):
            total = total or self.doc.page_count
            q = "tout" if self.nb else self.quoi.currentData()
            P = list(range(total))
            if q == "ici":
                P = [self.courante]
            elif q == "choix":
                P = [i for g in m.analyser_plages(self.plage.text(), total) for i in g]
            elif q in ("impaires", "paires"):
                P = P[q == "paires"::2]
            return P[::-1] if self.inv.isChecked() else P

        # ---- aperçu
        def composition(self):
            return composer(self.doc, self.geo, self.lot[self.rang], self.options())

        def page_zone(self):
            return self.lot[self.rang][0] if self.lot else self.courante

        def mode_zone(self, oui):
            self.ap.zone, self.ap.z, self.ap.a = oui, self.zone, None
            self.ap.setCursor(Qt.CrossCursor if oui else Qt.ArrowCursor)
            self.maj()

        def zone_choisie(self, z):
            self.zone = z
            self.bz.setChecked(False)
            self.maj()

        def aller(self, d):
            self.rang += d
            self.maj()

        def maj(self, *_):
            if not self.pret or not self.geo:
                return
            t = self.taille.currentData()
            self.larg.setVisible(t == "largeur")
            self.ech.setVisible(t == "echelle")
            self.tout.setEnabled(self.zone is not None)
            avis = ""
            try:
                self.lot = feuilles(self.pages(), self.pf.currentData())
            except m.Refus as x:
                self.lot, avis = [], str(x)
            self.rang = max(0, min(self.rang, len(self.lot) - 1))
            self.info.setText(f"Feuille {self.rang + 1} sur {len(self.lot)}" if self.lot else "")
            self.prec.setEnabled(self.rang > 0)
            self.suiv.setEnabled(self.rang < len(self.lot) - 1)
            self.ok.setEnabled(bool(self.lot))
            if self.ap.zone:
                avis = "Trace un cadre avec la souris autour de ce que tu veux imprimer."
            elif self.lot:
                _, poses, deborde = self.composition()
                _, s, d = poses[0]
                avis = f"Sur le papier : {d.width() / MM / 10:.1f} × {d.height() / MM / 10:.1f} cm ({100 * d.width() / s.width:.0f} %).".replace(".", ",", 2)
                if deborde:
                    avis += " Attention, ça dépasse de la feuille : les bords seront coupés."
            self.avis.setText(avis)
            self.ap.update()

        def valider(self):
            try:
                if not self.pages():
                    return self.f.alerte("Il n'y a aucune page à imprimer.")
            except m.Refus as x:
                return self.f.alerte(str(x))
            pr = self.pr
            pr.setCopyCount(self.n.value())
            pr.setCollateCopies(self.ass.isChecked())
            pr.setColorMode(QPrinter.GrayScale if self.coul.currentData() else QPrinter.Color)
            if self.rv.isEnabled():
                pr.setDuplex(self.rv.currentData())
            self.accept()

    return BoiteImpression

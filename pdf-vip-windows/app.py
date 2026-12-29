"""PDF VIP : fenêtre principale."""
import json
import os
import re
import sys
import time
import traceback
import webbrowser

import pymupdf as mu
from PySide6.QtCore import QBuffer, QByteArray, QLibraryInfo, QLocale, QPointF, QRectF, QSettings, QSize, QStandardPaths, Qt, QTimer, QTranslator
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QGuiApplication, QImage, QKeySequence, QPageLayout, QPageSize, QPainter,
                           QPainterPath, QPalette, QPen, QPixmap, QShortcut)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import *  # noqa

import moteur as m
import convertir
import fenetres
import themes
import travail
from actions2 import Actions2
from icones import ACCENT, icone, logo
from vue import Vignettes, Vue, image_page

NOM, VERSION = "PDF VIP", "2.4"
IMG = "Images (*.png *.jpg *.jpeg *.bmp *.gif *.tif *.tiff *.webp)"
PT_MM = 72 / 25.4

STYLE = """
* { font-family: 'Segoe UI', 'DejaVu Sans', sans-serif; font-size: 13px; color: @texte; }
QMainWindow, QDialog { background: @fond; }
#haut { background: @bandeau; }
#haut QToolButton { border: none; border-radius: 5px; padding: 5px; }
#haut QToolButton:hover { background: @bandeau_survol; }
#haut QToolButton:disabled { background: transparent; }
#menus { background: transparent; }
#menus::tab { color: @bandeau_texte; background: transparent; padding: 10px 11px 9px; border: none; border-bottom: 3px solid transparent; font-size: 14px; }
#menus::tab:hover { color: white; }
#menus::tab:selected { color: white; border-bottom: 3px solid @trait; font-weight: 600; }
#cherche { padding: 3px 8px; margin: 3px 8px 3px 4px; }
#ruban, #ruban > QWidget > QWidget { background: @surface; }
#ruban { border: none; border-bottom: 1px solid @ligne; }
#ruban QToolButton { border: 1px solid transparent; border-radius: 7px; padding: 5px 7px 4px; font-size: 12px; min-width: 54px; }
#ruban QToolButton:hover { background: @survol; }
#ruban QToolButton:checked { background: @selection; border-color: @bord_actif; }
#ruban QToolButton:disabled { color: @eteint; }
#ruban QToolButton::menu-indicator { image: none; }
#sep { background: @ligne; }
QTabWidget::pane { border: none; }
#docs > QTabBar { background: @onglets; }
#docs > QTabBar::tab { background: transparent; padding: 7px 12px; border-right: 1px solid @ligne; max-width: 260px; color: @texte2; }
#docs > QTabBar::tab:selected { background: @toile; color: @texte; font-weight: 600; }
#vignettes, #grille { background: @fond; border: none; border-right: 1px solid @ligne; outline: none; }
#grille { background: @toile; padding: 10px; }
#vignettes::item, #grille::item { border-radius: 8px; border: 2px solid transparent; color: @texte2; }
#vignettes::item:selected, #grille::item:selected { background: @selection; border-color: @bord_actif; color: @texte; }
#panneau { background: @fond; border: none; border-left: 1px solid @ligne; }
#panneau > QWidget > QWidget { background: @fond; }
#titre { font-size: 15px; font-weight: 600; }
#aide { color: @texte2; }
QStatusBar { background: @surface; border-top: 1px solid @ligne; }
QStatusBar::item { border: none; }
QStatusBar QToolButton { border: none; border-radius: 5px; padding: 3px; }
QStatusBar QToolButton:hover { background: @survol; }
QPushButton { background: @surface; border: 1px solid @bord; border-radius: 6px; padding: 7px 15px; }
QPushButton:hover { background: @survol; border-color: @bord_actif; }
QPushButton:default, #principal { background: @accent; border-color: @accent; color: white; }
QPushButton:default:hover, #principal:hover { background: @accent_survol; }
QPushButton:disabled { color: @eteint; background: @inactif; border-color: @toile; }
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit { background: @surface; border: 1px solid @bord; border-radius: 6px; padding: 5px 8px; selection-background-color: @accent; }
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QPlainTextEdit:focus { border-color: @accent; }
QListWidget { background: @surface; border: 1px solid @ligne; border-radius: 6px; outline: none; }
QListWidget::item { padding: 5px; }
QProgressBar { background: @ligne; border: none; border-radius: 4px; height: 8px; }
QProgressBar::chunk { background: @accent; border-radius: 4px; }
QTableWidget { background: @surface; border: 1px solid @ligne; gridline-color: @ligne; }
QHeaderView::section { background: @survol; border: none; border-bottom: 1px solid @ligne; padding: 6px; font-weight: 600; }
QListWidget::item:selected { background: @selection; color: @texte; }
QMenu { background: @surface; border: 1px solid @bord; padding: 5px; }
QMenu::item { padding: 7px 26px 7px 14px; border-radius: 5px; }
QMenu::item:selected { background: @selection; }
QMenu::item:disabled { color: @texte2; }
QToolTip { background: @bulle; color: white; border: none; padding: 5px; }
QScrollBar:vertical { background: transparent; width: 12px; margin: 0; }
QScrollBar:horizontal { background: transparent; height: 12px; margin: 0; }
QScrollBar::handle { background: @glissiere; border-radius: 4px; margin: 2px; min-height: 34px; min-width: 34px; }
QScrollBar::handle:hover { background: @glissiere_survol; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QComboBox::drop-down { border: none; width: 26px; }
QComboBox::down-arrow { image: url(@bas); width: 14px; height: 14px; }
QSpinBox, QDoubleSpinBox { padding-right: 20px; }
QSpinBox::up-button, QDoubleSpinBox::up-button { subcontrol-position: top right; border: none; width: 20px; height: 14px; }
QSpinBox::down-button, QDoubleSpinBox::down-button { subcontrol-position: bottom right; border: none; width: 20px; height: 14px; }
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow { image: url(@haut); width: 11px; height: 11px; }
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow { image: url(@bas); width: 11px; height: 11px; }
#docs > QTabBar::close-button { image: url(@croix); width: 12px; height: 12px; border-radius: 4px; padding: 2px; }
#docs > QTabBar::close-button:hover { background: @bord; }
#page { padding: 5px 6px; }
QTabWidget QTabBar::tab { padding: 8px 14px; }
#carte { background: @surface; border: 1px solid @ligne; border-radius: 10px; padding: 14px; text-align: left; font-size: 14px; }
#carte:hover { border-color: @bord_actif; background: @survol; }
#grandtitre { font-size: 27px; font-weight: 700; color: @titre; }
#fondaccueil { background: @fond; }
#zone, #zone > QWidget > QWidget { background: @fond; }
#gi { font-size: 14px; border: 1px solid @bord; border-radius: 6px; background: @surface; width: 30px; height: 28px; }
#gi:checked { background: @selection; border-color: @bord_actif; }
QCheckBox::indicator, QRadioButton::indicator { width: 15px; height: 15px; border: 1px solid @bord; background: @surface; }
QCheckBox::indicator { border-radius: 4px; }
QRadioButton::indicator { border-radius: 8px; }
QCheckBox::indicator:checked { background: @accent; border-color: @accent; image: url(@coche); }
QRadioButton::indicator:checked { background: @accent; border: 4px solid @selection; width: 9px; height: 9px; }
"""


def donnees_dir(*p):
    d = os.path.join(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation), *p)
    os.makedirs(d, exist_ok=True)
    return d


def png(im):
    b = QBuffer()
    b.open(QBuffer.ReadWrite)
    im.save(b, "PNG")
    return bytes(b.data())


class Attente:
    def __enter__(self):
        QGuiApplication.setOverrideCursor(Qt.WaitCursor)

    def __exit__(self, *a):
        QGuiApplication.restoreOverrideCursor()


# ==================================================================== un document ouvert
class Onglet(QWidget):
    def __init__(self, fen, document, nom):
        super().__init__()
        self.f, self.d, self.nom = fen, document, nom
        self.identifiant = f"{os.getpid()}-{time.time_ns()}"
        self._cache = {}
        self.a_sauver = document.modifie
        self.averti_signature = False
        self.vue = Vue(self)
        self.vign = Vignettes(self)
        self.vign.setMinimumWidth(120)
        self.grille = Vignettes(self, 150, True)
        self.pile = QStackedWidget()
        self.pile.addWidget(self.vue)
        self.pile.addWidget(self.grille)
        s = QSplitter()
        s.addWidget(self.vign)
        s.addWidget(self.pile)
        s.setSizes([175, 900])
        s.setStretchFactor(1, 1)
        s.setHandleWidth(1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(s)
        self.vign.currentRowChanged.connect(lambda n: self.vue.aller(n) if self.vign.hasFocus() else None)
        self.vign.itemClicked.connect(lambda i: self.vue.aller(self.vign.row(i)))
        self.grille.itemDoubleClicked.connect(lambda i: (self.f.menus.setCurrentIndex(0), self.vue.aller(self.grille.row(i))))
        for v in (self.vign, self.grille):
            v.deplacer.connect(self.deplacer)
            v.setContextMenuPolicy(Qt.CustomContextMenu)
            v.customContextMenuRequested.connect(lambda p, v=v: self.f.menu_pages(v.mapToGlobal(p)))
            QShortcut(QKeySequence.Delete, v, lambda: self.f.supprimer_pages(), context=Qt.WidgetShortcut)
        self.vue.page_changee.connect(self._page)
        self.vue.zoom_change.connect(lambda z: self.f.maj_etat())
        self.vue.info.connect(self.f.dire)
        self.vue.construire(False)
        self.vign.construire()
        self.grille.construire()

    def _page(self, n):
        if not self.vign.hasFocus() and n < self.vign.count():
            self.vign.setCurrentRow(n)
        self.f.maj_etat()

    # -- lectures mises en cache jusqu'à la prochaine modification
    def _lu(self, cle, f):
        if cle not in self._cache:
            try:
                self._cache[cle] = f()
            except Exception:
                self._cache[cle] = []
        return self._cache[cle]

    def lignes(self, n):
        return self._lu(("l", n), lambda: m.lignes_de_texte(self.d.doc[n]))

    def images(self, n):
        return self._lu(("i", n), lambda: m.images_de_page(self.d.doc[n]))

    def champs(self, n):
        return self._lu(("c", n), lambda: m.champs(self.d.doc[n]))

    def commentaires(self):
        return self._lu("com", lambda: m.commentaires(self.d.doc))

    # -- modification
    def agir(self, fonction, *a, pages=None, structure=False, commentaires=False, choisir=None, **k):
        """Point de passage unique de toutes les modifications. Renvoie False en cas d'échec."""
        if self.d.signe_numeriquement and not self.averti_signature and not self.d.lecture_seule:
            if not self.f.confirmer("Ce PDF contient une signature électronique", "Le modifier la rendra invalide. "
                                    "Enregistre-le sous un autre nom pour garder l'original signé.", "Modifier quand même"):
                return False
            self.averti_signature = True
        try:
            with Attente():
                self.resultat = self.d.modifier(fonction, *a, **k)
        except m.Refus as x:
            self.f.alerte(str(x))
            self.tout_rafraichir()
            return False
        except Exception as x:
            noter_erreur()
            self.f.alerte("Cette action n'a pas marché sur ce PDF. Ton document est resté comme avant.", str(x))
            self.tout_rafraichir()
            return False
        self.apres(pages, structure, choisir)
        return True

    def apres(self, pages=None, structure=False, choisir=None):
        self._cache.clear()
        self.a_sauver = True
        if structure:
            self.tout_rafraichir(choisir)
        else:
            for n in range(self.d.doc.page_count) if pages is None else pages:
                self.vue.rafraichir(n)
                self.vign.rafraichir(n)
                self.grille.rafraichir(n)
        self.f.maj_titre(self)
        self.f.maj_etat()
        self.f.panneau.maj_commentaires()

    def tout_rafraichir(self, choisir=None):
        self._cache.clear()
        self.vue.construire()
        self.vign.construire(choisir)
        self.grille.construire(choisir)

    def historique(self, sens):
        self.vue.abandonner()
        with Attente():
            ok = self.d.annuler() if sens < 0 else self.d.retablir()
        if ok:
            self.apres(structure=True)

    def deplacer(self, pages, cible):
        n = self.d.doc.page_count
        nouveau = [i for i in range(cible) if i not in pages] + pages + [i for i in range(cible, n) if i not in pages]
        if pages and nouveau != list(range(n)):
            debut = len([i for i in range(cible) if i not in pages])
            self.agir(m.deplacer_pages, pages, cible, structure=True, choisir=range(debut, debut + len(pages)))

    def pages_choisies(self):
        v = self.grille if self.pile.currentIndex() else self.vign
        return v.choisies() or [self.vue.courante]

    def editer_commentaire(self, c):
        t = self.f.demander_texte("Commentaire", c["texte"], vide=True)
        if t is not None and t != c["texte"]:
            self.agir(m.modifier_annot, c["page"], c["xref"], texte=t, pages=[c["page"]], commentaires=True)


# ==================================================================== panneau de droite
class Panneau(QScrollArea):
    COULEURS = ["#000000", "#1F4E9E", "#C62828", "#1E8E4E", "#E67E22", "#7B3FA0", "#FFD400", "#7CE07C", "#7FD3F7", "#FF9EC4", "#808080", "#FFFFFF"]
    TITRES = {"deplacer": "Lecture", "main": "Sélection", "editer": "Modifier", "texte": "Ajouter du texte", "surligner": "Surligner", "souligner": "Souligner",
              "barrer": "Barrer", "note": "Note", "encre": "Crayon", "rectangle": "Rectangle", "ellipse": "Ellipse", "trait": "Trait",
              "fleche": "Flèche", "zone": "Zone de texte", "recadrer": "Recadrer", "caviarder": "Caviarder", "coche": "Coche",
              "croix": "Croix", "date": "Date du jour", "f_texte": "Champ de texte", "f_multi": "Champ de plusieurs lignes", "f_case": "Case à cocher",
              "f_liste": "Liste de choix", "f_signature": "Zone à signer"}
    AIDES = {"deplacer": "Glisse avec la souris pour déplacer la page. Double-clic ou Ctrl + molette pour zoomer, ou deux doigts sur un écran tactile. Clique sur un champ de formulaire pour le remplir. Pour copier du texte, choisis « Sélection ».",
             "main": "Glisse sur le texte pour le sélectionner, puis Ctrl+C. Clique sur un champ de formulaire pour le remplir.",
             "editer": "Clique sur une ligne de texte pour la corriger, ou sur une image pour la remplacer. Entrée pour valider, Échap pour annuler. La barre bleue déplace le texte.",
             "texte": "Clique où tu veux écrire. Entrée pour valider.",
             "surligner": "Glisse sur le texte.", "souligner": "Glisse sur le texte.", "barrer": "Glisse sur le texte.",
             "note": "Clique à l'endroit du commentaire.", "encre": "Dessine à main levée.", "rectangle": "Glisse pour tracer.",
             "ellipse": "Glisse pour tracer.", "trait": "Glisse pour tracer.", "fleche": "Glisse vers la pointe.",
             "zone": "Glisse pour tracer le cadre, puis écris.",
             "recadrer": "Glisse sur la page pour choisir ce que tu gardes, ou règle les marges à retirer.",
             "caviarder": "Glisse sur ce qui doit disparaître. Le contenu est vraiment supprimé du fichier.",
             "coche": "Clique dans la case.", "croix": "Clique dans la case.", "date": "Clique où poser la date.", "f_signature": "Glisse pour tracer l'endroit où la personne doit signer.",
             "f_case": "Clique où tu veux une case. Clique sur un champ existant pour le renommer ou le supprimer.",
             **{k: "Glisse pour tracer le champ. Clique sur un champ existant pour le renommer ou le supprimer." for k in ("f_texte", "f_multi", "f_liste")}}
    DEFAUTS = {"surligner": dict(couleur=(1, .83, 0)), "souligner": dict(couleur=(.12, .56, .31)), "barrer": dict(couleur=(.78, .16, .16)),
               "note": dict(couleur=(1, .83, 0)), **{k: dict(couleur=(.78, .16, .16)) for k in ("encre", "rectangle", "ellipse", "trait", "fleche")},
               "coche": dict(taille=16.0), "croix": dict(taille=16.0)}

    def __init__(self, f):
        super().__init__()
        self.f = f
        self.setObjectName("panneau")
        self.setWidgetResizable(True)
        self.setFixedWidth(262)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        w = QWidget()
        self.setWidget(w)
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)
        self.titre, self.aide = QLabel(objectName="titre"), QLabel(objectName="aide", wordWrap=True)
        lay.addWidget(self.titre)
        lay.addWidget(self.aide)
        self.styles = {}
        self.outil = "main"
        self._bloque = False

        def section():
            s = QWidget()
            g = QVBoxLayout(s)
            g.setContentsMargins(0, 6, 0, 0)
            g.setSpacing(7)
            lay.addWidget(s)
            return s, g
        self.s_couleur, g = section()
        g.addWidget(QLabel("Couleur"))
        gr = QGridLayout()
        gr.setSpacing(6)
        self.pastilles = []
        for i, c in enumerate(self.COULEURS):
            b = QToolButton()
            b.setFixedSize(30, 26)
            b.setToolTip(c)
            b.clicked.connect(lambda _=0, c=c: self.changer(couleur=QColor(c).getRgbF()[:3]))
            gr.addWidget(b, i // 6, i % 6)
            self.pastilles.append((b, c))
        g.addLayout(gr)
        b = QPushButton("Autre couleur…")
        b.clicked.connect(self.autre_couleur)
        g.addWidget(b)
        self.s_texte, g = section()
        g.addWidget(QLabel("Police"))
        self.famille = QComboBox()
        for k, v in m.FAMILLES.items():
            self.famille.addItem(k, v)
        self.famille.activated.connect(lambda *_: self.changer(famille=self.famille.currentData()))
        g.addWidget(self.famille)
        h = QHBoxLayout()
        self.taille = QDoubleSpinBox(minimum=3, maximum=300, decimals=1, singleStep=1, suffix=" pt")
        self.taille.valueChanged.connect(lambda v: self.changer(taille=v))
        h.addWidget(self.taille, 1)
        self.gras, self.ital = QToolButton(text="G", checkable=True), QToolButton(text="I", checkable=True)
        for b, cle, css in ((self.gras, "gras", "font-weight:800"), (self.ital, "italique", "font-style:italic")):
            b.setObjectName("gi")
            b.setStyleSheet(css)
            b.setToolTip("Gras" if cle == "gras" else "Italique")
            b.clicked.connect(lambda on, c=cle: self.changer(**{c: on}))
            h.addWidget(b)
        g.addLayout(h)
        self.s_trait, g = section()
        g.addWidget(QLabel("Épaisseur"))
        self.epais = QDoubleSpinBox(minimum=.5, maximum=30, singleStep=.5, decimals=1, suffix=" pt")
        self.epais.valueChanged.connect(lambda v: self.changer(epaisseur=v))
        g.addWidget(self.epais)
        self.s_crop, g = section()
        self.marges = []
        fl = QFormLayout()
        for nom in ("Gauche", "Haut", "Droite", "Bas"):
            s = QDoubleSpinBox(minimum=0, maximum=2000, decimals=1, suffix=" mm")
            s.valueChanged.connect(lambda *_: self._marges_changees())
            fl.addRow(nom, s)
            self.marges.append(s)
        g.addLayout(fl)
        self.portee = QComboBox()
        self.portee.addItems(["Cette page", "Toutes les pages", "Pages choisies à gauche"])
        g.addWidget(self.portee)
        b = QPushButton("Recadrer", objectName="principal")
        b.clicked.connect(self.recadrer)
        g.addWidget(b)
        b = QPushButton("Revenir au format d'origine")
        b.clicked.connect(lambda: self.f.o and self.f.o.agir(m.annuler_recadrage, self._pages(), structure=True))
        g.addWidget(b)
        self.s_com, g = section()
        self.t_com = QLabel("Commentaires")
        g.addWidget(self.t_com)
        self.liste = QListWidget()
        self.liste.setWordWrap(True)
        self.liste.setMinimumHeight(260)
        self.liste.itemClicked.connect(lambda i: self.f.o.vue.aller(i.data(Qt.UserRole)["page"], i.data(Qt.UserRole)["rect"]))
        self.liste.itemDoubleClicked.connect(lambda i: self.f.o.editer_commentaire(i.data(Qt.UserRole)))
        g.addWidget(self.liste)
        b = QPushButton("Supprimer ce commentaire")
        b.clicked.connect(self.suppr_com)
        g.addWidget(b)
        lay.addStretch(1)
        self.pour("main", False)

    @property
    def style(self):
        return self.styles.setdefault(self.outil, dict(dict(couleur=(0, 0, 0), taille=12.0, famille="sans", gras=False, italique=False,
                                                            epaisseur=2.0, opacite=1.0), **self.DEFAUTS.get(self.outil, {})))

    def charger_style(self, s):
        self.style.update(s)
        self._afficher()

    def _afficher(self):
        self._bloque = True
        s = self.style
        self.taille.setValue(s["taille"])
        self.epais.setValue(s["epaisseur"])
        self.gras.setChecked(s["gras"])
        self.ital.setChecked(s["italique"])
        self.famille.setCurrentIndex(self.famille.findData(s["famille"]))
        actuelle = QColor.fromRgbF(*s["couleur"]).name().upper()
        for b, c in self.pastilles:
            b.setStyleSheet(f"QToolButton{{background:{c};border-radius:6px;border:{'3px solid ' + themes.C['bord_actif'] if c == actuelle else '1px solid ' + themes.C['bord']}}}")
        self._bloque = False

    def changer(self, **k):
        if self._bloque:
            return
        self.style.update(k)
        self._afficher()
        if self.f.o:
            self.f.o.vue.styler_editeur()

    def autre_couleur(self):
        c = QColorDialog.getColor(QColor.fromRgbF(*self.style["couleur"]), self, "Couleur")
        if c.isValid():
            self.changer(couleur=c.getRgbF()[:3])

    def pour(self, outil, commenter):
        self.outil = outil
        self.titre.setText(self.TITRES.get(outil, ""))
        self.aide.setText(self.AIDES.get(outil, ""))
        self.s_couleur.setVisible(outil not in ("deplacer", "main", "recadrer", "caviarder") and not outil.startswith("f_"))
        self.s_texte.setVisible(outil in ("editer", "texte", "date", "zone", "coche", "croix"))
        self.s_trait.setVisible(outil in ("encre", "rectangle", "ellipse", "trait", "fleche"))
        self.s_crop.setVisible(outil == "recadrer")
        self.s_com.setVisible(commenter)
        self._afficher()
        if commenter:
            self.maj_commentaires()

    def maj_commentaires(self):
        if self.s_com.isHidden():
            return
        self.liste.clear()
        coms = self.f.o.commentaires() if self.f.o else []
        self.t_com.setText(f"Commentaires ({len(coms)})")
        for c in coms:
            t = f"Page {c['page'] + 1} · {c['genre']}" + (f" · {c['auteur']}" if c["auteur"] else "") + (f"\n{c['texte']}" if c["texte"] else "")
            i = QListWidgetItem(t)
            i.setData(Qt.UserRole, c)
            self.liste.addItem(i)

    def suppr_com(self):
        i = self.liste.currentItem()
        if i:
            c = i.data(Qt.UserRole)
            self.f.o.agir(m.modifier_annot, c["page"], c["xref"], supprimer=True, pages=[c["page"]])

    # -- recadrage
    def marges_depuis(self, *pts):
        self._bloque = True
        for s, v in zip(self.marges, pts):
            s.setValue(max(0, v) / PT_MM)
        self._bloque = False
        self._marges_changees()

    def _marges_changees(self):
        if not self._bloque and self.f.o:
            self.f.o.vue.montrer_recadrage([s.value() * PT_MM for s in self.marges])

    def _pages(self):
        o = self.f.o
        i = self.portee.currentIndex()
        return [o.vue.courante] if i == 0 else list(range(o.d.doc.page_count)) if i == 1 else o.pages_choisies()

    def recadrer(self):
        v = [s.value() * PT_MM for s in self.marges]
        if self.f.o and any(v) and self.f.o.agir(m.recadrer, self._pages(), v, structure=True):
            self.marges_depuis(0, 0, 0, 0)


# ==================================================================== boîtes de dialogue
class Boite(QDialog):
    def __init__(self, f, titre, ok="OK", largeur=440):
        super().__init__(f)
        self.f = f
        self.setWindowTitle(titre)
        self.setMinimumWidth(largeur)
        ext = QVBoxLayout(self)
        ext.setContentsMargins(20, 18, 20, 16)
        ext.setSpacing(12)
        self.lay = QVBoxLayout()
        self.lay.setSpacing(10)
        ext.addLayout(self.lay)
        h = QHBoxLayout()
        h.addStretch(1)
        a = QPushButton("Annuler")
        a.clicked.connect(self.reject)
        self.ok = QPushButton(ok)
        self.ok.setDefault(True)
        self.ok.setMinimumWidth(self.ok.fontMetrics().horizontalAdvance(ok) + 60)
        self.ok.clicked.connect(self.valider)
        h.addWidget(a)
        h.addWidget(self.ok)
        ext.addLayout(h)

    def texte(self, t):
        l = QLabel(t, wordWrap=True, objectName="aide")
        self.lay.addWidget(l)
        return l

    def valider(self):
        self.accept()


class BoiteFusion(Boite):
    def __init__(self, f):
        super().__init__(f, "Fusionner des PDF", "Fusionner", 560)
        self.texte("Ajoute des PDF ou des images, puis glisse-les dans l'ordre voulu.")
        h = QHBoxLayout()
        self.liste = QListWidget()
        self.liste.setDragDropMode(QListWidget.InternalMove)
        self.liste.setMinimumHeight(260)
        h.addWidget(self.liste, 1)
        v = QVBoxLayout()
        for ic, t, fn in (("inserer", "Ajouter…", self.ajouter), ("haut", "Monter", lambda: self.bouger(-1)),
                          ("bas", "Descendre", lambda: self.bouger(1)), ("supprimer", "Retirer", lambda: self.liste.takeItem(self.liste.currentRow()))):
            b = QPushButton(icone(ic), t)
            b.setAutoDefault(False)
            b.clicked.connect(lambda _=0, fn=fn: fn())
            v.addWidget(b)
        v.addStretch(1)
        h.addLayout(v)
        self.lay.addLayout(h)

    def ajouter(self, chemins=None):
        for c in chemins or self.f.choisir_fichiers("PDF et images (*.pdf *.png *.jpg *.jpeg *.bmp *.gif *.tif *.tiff *.webp)"):
            i = QListWidgetItem(icone("image" if c.lower().endswith(m.IMAGES) else "vierge"), os.path.basename(c))
            i.setData(Qt.UserRole, c)
            i.setToolTip(c)
            self.liste.addItem(i)

    def bouger(self, d):
        r = self.liste.currentRow()
        if 0 <= r + d < self.liste.count():
            i = self.liste.takeItem(r)
            self.liste.insertItem(r + d, i)
            self.liste.setCurrentRow(r + d)

    def chemins(self):
        return [self.liste.item(i).data(Qt.UserRole) for i in range(self.liste.count())]

    def valider(self):
        if self.liste.count() < 2:
            return self.f.alerte("Ajoute au moins deux fichiers.")
        self.accept()


class BoiteDivision(Boite):
    def __init__(self, f, total):
        super().__init__(f, "Diviser le PDF", "Diviser")
        self.total = total
        self.texte(f"Ce document a {total} pages. L'original n'est pas modifié.")
        self.a, self.b = QRadioButton("Un fichier toutes les"), QRadioButton("Aux pages que je choisis :")
        self.a.setChecked(True)
        self.n = QSpinBox(minimum=1, maximum=max(1, total - 1), suffix=" page(s)")
        h = QHBoxLayout()
        h.addWidget(self.a)
        h.addWidget(self.n)
        h.addStretch(1)
        self.lay.addLayout(h)
        self.lay.addWidget(self.b)
        self.t = QLineEdit(placeholderText="Exemple : 1-3, 4, 5-8 (un fichier par morceau)")
        self.t.textEdited.connect(lambda: self.b.setChecked(True))
        self.lay.addWidget(self.t)

    def valider(self):
        try:
            if self.a.isChecked():
                k = self.n.value()
                self.groupes = [list(range(i, min(self.total, i + k))) for i in range(0, self.total, k)]
            else:
                self.groupes = m.analyser_plages(self.t.text(), self.total)
        except m.Refus as x:
            return self.f.alerte(str(x))
        self.accept()


class BoiteProtection(Boite):
    def __init__(self, f):
        super().__init__(f, "Protéger par mot de passe", "Protéger")
        self.texte("Le PDF sera chiffré (AES 256 bits) au prochain enregistrement. Note bien le mot de passe : personne ne peut le retrouver.")
        fl = QFormLayout()
        self.u, self.u2, self.p = (QLineEdit(echoMode=QLineEdit.Password) for _ in range(3))
        fl.addRow("Mot de passe pour ouvrir", self.u)
        fl.addRow("Répète-le", self.u2)
        self.lay.addLayout(fl)
        self.lim = QCheckBox("Limiter aussi ce qu'on peut faire du PDF")
        self.lay.addWidget(self.lim)
        self.zone = QWidget()
        g = QVBoxLayout(self.zone)
        g.setContentsMargins(18, 0, 0, 0)
        self.imp, self.cop, self.mod = QCheckBox("Autoriser l'impression"), QCheckBox("Autoriser la copie du texte"), QCheckBox("Autoriser les modifications")
        self.imp.setChecked(True)
        for x in (self.imp, self.cop, self.mod):
            g.addWidget(x)
        g.addWidget(QLabel("Mot de passe propriétaire (pour tout débloquer)"))
        g.addWidget(self.p)
        self.zone.hide()
        self.lim.toggled.connect(lambda on: (self.zone.setVisible(on), self.adjustSize()))
        self.lay.addWidget(self.zone)

    def valider(self):
        u, p = self.u.text(), self.p.text()
        if u != self.u2.text():
            return self.f.alerte("Les deux mots de passe sont différents.")
        perm = -4
        if self.lim.isChecked():
            if not p or p == u:
                return self.f.alerte("Il faut un mot de passe propriétaire, différent de celui pour ouvrir.")
            perm = mu.PDF_PERM_ACCESSIBILITY
            if self.imp.isChecked():
                perm |= mu.PDF_PERM_PRINT | mu.PDF_PERM_PRINT_HQ
            if self.cop.isChecked():
                perm |= mu.PDF_PERM_COPY
            if self.mod.isChecked():
                perm |= mu.PDF_PERM_MODIFY | mu.PDF_PERM_ANNOTATE | mu.PDF_PERM_FORM | mu.PDF_PERM_ASSEMBLE
        elif not u:
            return self.f.alerte("Écris un mot de passe.")
        if max(len(u.encode()), len(p.encode())) > 39:
            return self.f.alerte("Mot de passe trop long (39 caractères au maximum).")
        self.protection = dict(user=u, owner=p or u, perm=perm)
        self.accept()


class Ardoise(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(520, 200)
        self.traits, self.couleur = [], QColor("#10307A")
        self.setCursor(Qt.CrossCursor)

    def mousePressEvent(self, e):
        self.traits.append([e.position()])

    def mouseMoveEvent(self, e):
        if self.traits:
            self.traits[-1].append(e.position())
            self.update()

    def dessin(self, p):
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(self.couleur, 2.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        for t in self.traits:
            ch = QPainterPath(t[0])
            for a, b in zip(t[1:], t[2:]):
                ch.quadTo(a, (a + b) / 2)
            if len(t) > 1:
                ch.lineTo(t[-1])
            p.drawPath(ch)

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), Qt.white)
        p.setPen(QColor("#C3CCDA"))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        p.drawLine(30, 150, 490, 150)
        self.dessin(p)

    def image(self):
        im = QImage(1560, 600, QImage.Format_ARGB32)
        im.fill(Qt.transparent)
        p = QPainter(im)
        p.scale(3, 3)
        self.dessin(p)
        p.end()
        return rogner(im)


def rogner(im):
    """Enlève le vide transparent autour du dessin."""
    im = im.convertToFormat(QImage.Format_RGBA8888)
    px = mu.Pixmap(mu.csRGB, im.width(), im.height(), bytes(im.constBits())[:im.sizeInBytes()], True)
    al = bytes(px.samples)[3::4]
    w, h = im.width(), im.height()
    lignes = [y for y in range(h) if any(al[y * w:(y + 1) * w])]
    if not lignes:
        return None
    cols = [x for x in range(w) if any(al[x::w])]
    return im.copy(cols[0], lignes[0], cols[-1] - cols[0] + 1, lignes[-1] - lignes[0] + 1)


def detourer(im):
    """Rend transparent le papier blanc d'une signature photographiée."""
    im = im.convertToFormat(QImage.Format_ARGB32)
    if im.width() > 900:
        im = im.scaledToWidth(900, Qt.SmoothTransformation)
    if im.height() > 900:
        im = im.scaledToHeight(900, Qt.SmoothTransformation)
    d = bytearray(bytes(im.constBits())[:im.sizeInBytes()])
    for i in range(0, len(d), 4):
        lum = (d[i] * 11 + d[i + 1] * 59 + d[i + 2] * 30) // 100
        d[i + 3] = min(d[i + 3], max(0, min(255, (200 - lum) * 4)))
    r = QImage(bytes(d), im.width(), im.height(), im.bytesPerLine(), QImage.Format_ARGB32).copy()
    return rogner(r)


class BoiteSignature(Boite):
    def __init__(self, f):
        super().__init__(f, "Signature", "Placer la signature", 580)
        self.ongl = QTabWidget()
        self.lay.addWidget(self.ongl)
        self.dossier = donnees_dir("signatures")
        self.liste = QListWidget()
        self.liste.setViewMode(QListView.IconMode)
        self.liste.setIconSize(QSize(220, 90))
        self.liste.setMovement(QListView.Static)
        self.liste.setSpacing(8)
        for n in sorted(os.listdir(self.dossier)):
            pm = QPixmap(os.path.join(self.dossier, n))
            if not pm.isNull():
                i = QListWidgetItem(pm.scaled(220, 90, Qt.KeepAspectRatio, Qt.SmoothTransformation), "")
                i.setData(Qt.UserRole, os.path.join(self.dossier, n))
                self.liste.addItem(i)
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(self.liste)
        b = QPushButton("Supprimer cette signature")
        b.setAutoDefault(False)
        b.clicked.connect(self.oublier)
        v.addWidget(b)
        if self.liste.count():
            self.ongl.addTab(w, "Mes signatures")
            self.liste.setCurrentRow(0)
        self.liste.itemDoubleClicked.connect(lambda *_: self.valider())
        w = QWidget()
        v = QVBoxLayout(w)
        self.ard = Ardoise()
        v.addWidget(self.ard)
        h = QHBoxLayout()
        for t, c in (("Bleu", "#10307A"), ("Noir", "#111111")):
            b = QPushButton(t)
            b.setAutoDefault(False)
            b.clicked.connect(lambda _=0, c=c: (setattr(self.ard, "couleur", QColor(c)), self.ard.update()))
            h.addWidget(b)
        b = QPushButton("Effacer")
        b.setAutoDefault(False)
        b.clicked.connect(lambda: (self.ard.traits.clear(), self.ard.update()))
        h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        self.ongl.addTab(w, "Dessiner")
        w = QWidget()
        v = QVBoxLayout(w)
        self.nom = QLineEdit(placeholderText="Écris ton nom")
        self.ap = QLabel(alignment=Qt.AlignCenter)
        self.ap.setMinimumHeight(130)
        self.ap.setStyleSheet("background:white;border:1px solid #C3CCDA")
        self.nom.textChanged.connect(lambda: self.ap.setPixmap(QPixmap.fromImage(self.ecrite()).scaledToHeight(90, Qt.SmoothTransformation)
                                                               if self.nom.text().strip() else QPixmap()))
        v.addWidget(self.nom)
        v.addWidget(self.ap)
        self.ongl.addTab(w, "Écrire")
        w = QWidget()
        v = QVBoxLayout(w)
        l = QLabel("Signe sur une feuille blanche, prends-la en photo, puis choisis la photo. Le papier devient transparent.", wordWrap=True)
        self.im_photo = None
        self.ap2 = QLabel(alignment=Qt.AlignCenter)
        self.ap2.setMinimumHeight(120)
        b = QPushButton("Choisir une photo…")
        b.setAutoDefault(False)
        b.clicked.connect(self.photo)
        for x in (l, b, self.ap2):
            v.addWidget(x)
        self.ongl.addTab(w, "Photo")
        self.garder = QCheckBox("Garder cette signature pour la prochaine fois (sur cet ordinateur)")
        self.garder.setChecked(True)
        self.lay.addWidget(self.garder)
        self.texte("C'est une signature simple, l'image de ta signature. Ce n'est pas une signature électronique certifiée.")

    def oublier(self):
        i = self.liste.currentItem()
        if i:
            os.remove(i.data(Qt.UserRole))
            self.liste.takeItem(self.liste.row(i))

    def ecrite(self):
        dispo = set(QFontDatabase.families())
        f = QFont(next((x for x in ("Segoe Script", "Ink Free", "Brush Script MT", "Lucida Handwriting") if x in dispo), "Times New Roman"))
        f.setPixelSize(150)
        f.setItalic(True)
        im = QImage(max(200, 120 * len(self.nom.text()) + 200), 320, QImage.Format_ARGB32)
        im.fill(Qt.transparent)
        p = QPainter(im)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setFont(f)
        p.setPen(QColor("#10307A"))
        p.drawText(im.rect(), Qt.AlignCenter, self.nom.text())
        p.end()
        return rogner(im) or im

    def photo(self):
        r = self.f.choisir_image()
        if r:
            with Attente():
                self.im_photo = detourer(r[0])
            if self.im_photo is None:
                return self.f.alerte("Je ne vois pas de signature sur cette photo. Essaie avec une feuille plus claire.")
            self.ap2.setPixmap(QPixmap.fromImage(self.im_photo).scaled(400, 120, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def valider(self):
        t = self.ongl.tabText(self.ongl.currentIndex())
        if t == "Mes signatures":
            i = self.liste.currentItem()
            self.image = QImage(i.data(Qt.UserRole)) if i else None
        elif t == "Dessiner":
            self.image = self.ard.image()
        elif t == "Écrire":
            self.image = self.ecrite() if self.nom.text().strip() else None
        else:
            self.image = self.im_photo
        if self.image is None or self.image.isNull():
            return self.f.alerte("Il n'y a pas encore de signature.")
        if t != "Mes signatures" and self.garder.isChecked():
            self.image.save(os.path.join(self.dossier, f"{int(time.time() * 1000)}.png"))
        self.accept()


# ==================================================================== fenêtre
Actions2.B = fenetres.fabrique_boites(Boite)


class Fenetre(QMainWindow, Actions2):
    def __init__(self):
        super().__init__()
        self.reg = QSettings(NOM, NOM)
        self.setWindowTitle(NOM)
        self.setMinimumSize(980, 620)
        self.resize(1360, 860)
        self.setAcceptDrops(True)
        self.outils, self.besoin_doc = {}, []
        centre = QWidget()
        self.setCentralWidget(centre)
        v = QVBoxLayout(centre)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        v.addWidget(self._haut())
        v.addWidget(self._ruban())
        h = QHBoxLayout()
        h.setSpacing(0)
        self.pile = QStackedWidget()
        self.docs = QTabWidget(objectName="docs", tabsClosable=True, movable=True, documentMode=True)
        self.docs.setCornerWidget(self.cherche)
        self.docs.tabBar().setElideMode(Qt.ElideRight)
        self.docs.tabBar().setDrawBase(False)
        self.docs.tabCloseRequested.connect(lambda i: self.fermer(self.docs.widget(i)))
        self.docs.currentChanged.connect(self._onglet_change)
        self.pile.addWidget(self._accueil())
        self.pile.addWidget(self.docs)
        h.addWidget(self.pile, 1)
        self.panneau = Panneau(self)
        h.addWidget(self.panneau)
        v.addLayout(h, 1)
        self._bas()
        for k, fn in ((QKeySequence.Open, self.ouvrir), (QKeySequence.Save, self.enregistrer), ("Ctrl+Shift+S", self.enregistrer_sous),
                      (QKeySequence.Print, self.imprimer), ("Ctrl+Z", lambda: self.historique(-1)), ("Ctrl+Y", lambda: self.historique(1)),
                      ("Ctrl+F", lambda: (self.cherche.setFocus(), self.cherche.selectAll())), ("Ctrl+C", self.copier),
                      ("Ctrl+W", lambda: self.o and self.fermer(self.o)), ("Ctrl++", lambda: self.zoomer(1.2)), ("Ctrl+=", lambda: self.zoomer(1.2)),
                      ("Ctrl+-", lambda: self.zoomer(1 / 1.2)), ("Ctrl+0", lambda: self.o and self.o.vue.ajuster("largeur"))):
            QShortcut(QKeySequence(k), self, fn)
        self.sauv = QTimer(self, interval=45000, timeout=self.sauvegarde_auto)
        self.sauv.start()
        geo = self.reg.value("geometrie")
        if geo:
            self.restoreGeometry(geo)
        self.maj_etat()
        self.maj_visibilite()

    # ------------------------------------------------------------ construction
    def _haut(self):
        w = QWidget(objectName="haut")
        h = QHBoxLayout(w)
        h.setContentsMargins(10, 0, 12, 0)
        h.setSpacing(3)
        l = QLabel()
        l.setPixmap(logo().pixmap(26, 26))
        h.addWidget(l)
        h.addSpacing(6)
        for ic, t, fn, doc in (("accueil", "Accueil", self.aller_accueil, 0), ("ouvrir", "Ouvrir (Ctrl+O)", self.ouvrir, 0),
                               ("enregistrer", "Enregistrer (Ctrl+S)", self.enregistrer, 1), ("imprimer", "Imprimer (Ctrl+P)", self.imprimer, 1), ("envoyer", "Envoyer par mail", self.envoyer_mail, 1),
                               ("annuler", "Annuler (Ctrl+Z)", lambda: self.historique(-1), 0), ("retablir", "Rétablir (Ctrl+Y)", lambda: self.historique(1), 0)):
            b = dessiner(QToolButton(toolTip=t), ic, "#FFFFFF")
            b.setIconSize(QSize(20, 20))
            b.clicked.connect(lambda _=0, fn=fn: fn())
            h.addWidget(b)
            if doc:
                self.besoin_doc.append(b)
            if ic == "annuler":
                self.b_annuler = b
            if ic == "retablir":
                self.b_retablir = b
        h.addSpacing(10)
        self.menus = QTabBar(objectName="menus", drawBase=False, expanding=False)
        self.menus.setUsesScrollButtons(True)
        self.menus.setElideMode(Qt.ElideNone)
        h.addWidget(self.menus, 1)
        b = dessiner(QToolButton(toolTip="Thèmes de couleurs"), "palette", "#FFFFFF")
        b.setIconSize(QSize(21, 21))
        b.clicked.connect(self.choisir_theme)
        h.addWidget(b)
        self.cherche = QLineEdit(objectName="cherche", placeholderText="Chercher dans le PDF", clearButtonEnabled=True)
        self.cherche.setFixedWidth(230)
        self.cherche.returnPressed.connect(self.chercher)
        self.cherche.textChanged.connect(lambda t: self.o and not t and self.o.vue.montrer_trouves([], 0))
        self.besoin_doc.append(self.cherche)
        return w

    def _ruban(self):
        self.ruban = QStackedWidget()
        self.ruban.setFixedHeight(82)
        S = None
        A = lambda a: (lambda: self.action_doc(a))
        X = lambda f: (lambda: self.exporter(f))
        ia = lambda site: [("Résumer le document", lambda: self.ia(site, "resume")), ("Traduire…", lambda: self.ia(site, "traduire")),
                           ("Corriger les fautes", lambda: self.ia(site, "corriger")), ("Repérer un texte écrit par une IA", lambda: self.ia(site, "detecter")), ("Expliquer simplement", lambda: self.ia(site, "expliquer")),
                           ("Poser ma propre question", lambda: self.ia(site, "libre"))]
        plan = [
            ("Accueil", [("ouvrir", "Ouvrir", self.ouvrir, 0), ("nouveau", "Créer", [("À partir de fichiers (Word, Excel, images…)…", self.creer_fichiers), ("À partir d'images…", self.creer_images), ("À partir d'un modèle…", self.creer_modele),
                                                   ("Avec le scanner…", self.numeriser), ("Avec le texte copié", self.creer_presse_papiers), ("Page vierge", self.creer_vierge)], 0),
                         ("fusionner", "Fusionner", self.fusionner, 0), S, ("enregistrer", "Enregistrer", self.enregistrer, 1),
                         ("enregistrersous", "Enregistrer\nsous", self.enregistrer_sous, 1), ("compresser", "Compresser", [(n + "…", lambda n=n: self.compresser(n)) for n in m.NIVEAUX], 1),
                         ("imprimer", "Imprimer", self.imprimer, 1), ("envoyer", "Envoyer\npar mail", self.envoyer_mail, 1), S, ("main", "Main", "deplacer", 1), ("curseur", "Sélection", "main", 1), ("editer", "Modifier", "editer", 1),
                         ("signature", "Signer", self.signer, 1)]),
            ("Modifier", [("main", "Main", "deplacer", 1), ("curseur", "Sélection", "main", 1), ("editer", "Texte et\nimages", "editer", 1), ("texte", "Ajouter\ndu texte", "texte", 1),
                          ("image", "Ajouter\nune image", self.ajouter_image, 1), S, ("entete", "En-tête et\npied de page", A("entete"), 1), ("filigrane", "Filigrane", A("filigrane"), 1),
                          ("fond", "Arrière-plan", A("fond"), 1), ("bates", "Numéroter\n(Bates)", A("bates"), 1), S, ("recadrer", "Recadrer", "recadrer", 1),
                          ("tournerg", "Tourner\nà gauche", lambda: self.tourner(-90), 1), ("tournerd", "Tourner\nà droite", lambda: self.tourner(90), 1)]),
            ("Commenter", [("main", "Main", "deplacer", 1), ("curseur", "Sélection", "main", 1), S, ("surligner", "Surligner", "surligner", 1), ("souligner", "Souligner", "souligner", 1),
                           ("barrer", "Barrer", "barrer", 1), S, ("note", "Note", "note", 1), ("zone", "Zone de texte", "zone", 1), S, ("encre", "Crayon", "encre", 1),
                           ("rectangle", "Rectangle", "rectangle", 1), ("ellipse", "Ellipse", "ellipse", 1), ("trait", "Trait", "trait", 1), ("fleche", "Flèche", "fleche", 1)]),
            ("Pages", [("tournerg", "Tourner\nà gauche", lambda: self.tourner(-90), 1), ("tournerd", "Tourner\nà droite", lambda: self.tourner(90), 1), S,
                       ("vierge", "Page\nvierge", self.inserer_vierge, 1), ("inserer", "Insérer\nun fichier", self.inserer_fichier, 1),
                       ("dupliquer", "Dupliquer", self.dupliquer, 1), ("supprimer", "Supprimer", self.supprimer_pages, 1), S,
                       ("extraire", "Extraire", self.extraire, 1), ("diviser", "Diviser", self.diviser, 1), ("fusionner", "Fusionner", self.fusionner, 0), S, ("balai", "Retirer les\npages vierges", A("vierges"), 1)]),
            ("Convertir", [("word", "Word", X("docx"), 1), ("tableau", "Excel", X("xlsx"), 1), ("ppt", "PowerPoint", X("pptx"), 1),
                           ("image", "Images", [("Images PNG…", X("png")), ("Images JPEG…", X("jpg"))], 1),
                           ("livre", "Autres\nformats", [("Livre numérique EPUB…", X("epub")), ("Page web HTML…", X("html")), ("Texte enrichi RTF…", X("rtf")), ("Texte simple…", X("txt")), ("Pour Pages d'Apple (fichier Word)…", X("docx"))], 1), S,
                           ("ocr", "OCR", A("ocr"), 1), S, ("nouveau", "Vers PDF", self.creer_fichiers, 0), ("lot", "Par lot", lambda: self.lot("convertir"), 0)]),
            ("Remplir et signer", [("main", "Main", "deplacer", 1), ("curseur", "Remplir les\nchamps", "main", 1), ("texte", "Texte", "texte", 1), ("coche", "Coche", "coche", 1), ("croix", "Croix", "croix", 1),
                                   ("date", "Date", "date", 1), S, ("signature", "Signature", self.signer, 1), ("envoyer", "Envoyer\npar mail", self.envoyer_mail, 1), ("signature", "Demander une\nsignature", self.demander_signature, 1), S,
                                   ("champ", "Champ\nde texte", "f_texte", 1), ("champmulti", "Plusieurs\nlignes", "f_multi", 1), ("champcase", "Case à\ncocher", "f_case", 1), ("champliste", "Liste", "f_liste", 1),
                                   ("signature", "Zone à\nsigner", "f_signature", 1), S, ("aplatir", "Figer le\nformulaire", self.figer, 1)]),
            ("Protéger", [("cadenas", "Mot de\npasse", self.proteger, 1), ("cadenasouvert", "Retirer la\nprotection", self.deproteger, 1), S,
                          ("caviarder", "Caviarder", "caviarder", 1), ("chercher", "Caviarder\nun mot", A("mot"), 1), ("balai", "Effacer les\ninfos cachées", self.nettoyer, 1), S,
                          ("certificat", "Signer avec\nun certificat", self.signer_certificat, 1), ("coche", "Vérifier les\nsignatures", self.verifier_signatures, 1),
                          ("cadenas", "Chiffrer par\ncertificat", self.chiffrer_certificat, 1), ("nouveau", "Mon\ncertificat", self.mon_certificat, 0)]),
            ("Outils", [("modele", "Modèles", self.creer_modele, 0), ("scanner", "Numériser", self.numeriser, 0), ("comparer", "Comparer", self.comparer, 0), ("recu", "Reçus", self.recus, 0), S,
                        ("ocr", "OCR", A("ocr"), 1), ("tableau", "Extraire des\ndonnées", lambda: self.lot("donnees"), 0), ("compresser", "Compresser", [(n + "…", lambda n=n: self.compresser(n)) for n in m.NIVEAUX], 1)]),
            ("Par lot", [(travail.ACTIONS[k][1], t, (lambda k=k: self.lot(k)), 0) for k, t in (("convertir", "Convertir"), ("creer", "Créer"), ("ocr", "OCR"), ("compresser", "Compresser"), ("imprimer", "Imprimer"), ("securiser", "Sécuriser"),
                         ("diviser", "Diviser"), ("signature", "Signer"), ("bates", "Bates"), ("entete", "En-tête"), ("vierges", "Pages\nvierges"), ("traduire", "Traduire"), ("fond", "Arrière-plan"), ("filigrane", "Filigrane"),
                         ("donnees", "Données"), ("recadrer", "Recadrer"), ("renommer", "Renommer"))]),
            ("IA", [("etincelle", "Claude", ia("claude"), 1), ("bulle", "ChatGPT", ia("chatgpt"), 1), S, ("coller", "Réponse\nen PDF", self.creer_presse_papiers, 0)]),
        ]
        for nom, boutons in plan:
            self.menus.addTab(nom)
            z = QScrollArea(objectName="ruban", widgetResizable=True)
            z.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(10, 4, 10, 4)
            h.setSpacing(3)
            for b in boutons:
                if b is None:
                    s = QFrame(objectName="sep")
                    s.setFixedSize(1, 52)
                    h.addSpacing(4)
                    h.addWidget(s)
                    h.addSpacing(4)
                    continue
                ic, t, act, doc = b
                tb = dessiner(QToolButton(text=t, toolButtonStyle=Qt.ToolButtonTextUnderIcon), ic)
                tb.setToolTip(t.replace("\n", " "))
                tb.setIconSize(QSize(25, 25))
                tb.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
                if isinstance(act, str):
                    tb.setCheckable(True)
                    tb.clicked.connect(lambda _=0, a=act: self.mettre_outil(a))
                    self.outils.setdefault(act, []).append(tb)
                elif isinstance(act, list):
                    menu = QMenu(tb)
                    for lib, fn in act:
                        menu.addAction(lib, fn)
                    tb.setMenu(menu)
                    tb.setPopupMode(QToolButton.InstantPopup)
                else:
                    tb.clicked.connect(lambda _=0, a=act: a())
                if doc:
                    self.besoin_doc.append(tb)
                h.addWidget(tb)
            if nom == "IA":
                l = QLabel("Choisis une action : le texte du PDF est copié et le site s'ouvre.\nColle avec Ctrl+V. Ensuite, copie la réponse et clique sur « Réponse en PDF » pour en faire un document.", objectName="aide")
                h.addSpacing(12)
                h.addWidget(l)
            h.addStretch(1)
            z.setWidget(w)
            self.ruban.addWidget(z)
        self.menus.currentChanged.connect(self._menu_change)
        return self.ruban

    def _bas(self):
        s = self.statusBar()
        s.setSizeGripEnabled(False)
        self.message = QLabel()
        s.addWidget(self.message, 1)

        def bouton(ic, t, fn):
            b = dessiner(QToolButton(toolTip=t), ic)
            b.clicked.connect(lambda: fn())
            self.besoin_doc.append(b)
            s.addPermanentWidget(b)
        bouton("haut", "Page précédente", lambda: self.o.vue.aller(self.o.vue.courante - 1))
        self.num = QSpinBox(objectName="page", minimum=1, buttonSymbols=QSpinBox.NoButtons, keyboardTracking=False)
        self.num.setFixedWidth(52)
        self.num.valueChanged.connect(lambda n: self.o and n - 1 != self.o.vue.courante and self.o.vue.aller(n - 1))
        s.addPermanentWidget(self.num)
        self.tot = QLabel()
        s.addPermanentWidget(self.tot)
        bouton("bas", "Page suivante", lambda: self.o.vue.aller(self.o.vue.courante + 1))
        s.addPermanentWidget(QLabel("   "))
        bouton("largeur", "Ajuster à la largeur (Ctrl+0)", lambda: self.o.vue.ajuster("largeur"))
        bouton("pageentiere", "Page entière", lambda: self.o.vue.ajuster("page"))
        bouton("loupemoins", "Réduire", lambda: self.zoomer(1 / 1.2))
        self.pct = QLabel()
        self.pct.setFixedWidth(46)
        self.pct.setAlignment(Qt.AlignCenter)
        s.addPermanentWidget(self.pct)
        bouton("loupeplus", "Agrandir", lambda: self.zoomer(1.2))
        self.besoin_doc.append(self.num)

    def _accueil(self):
        z = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
        w = QWidget()
        w.setObjectName("fondaccueil")
        z.setWidget(w)
        ext = QHBoxLayout(w)
        ext.addStretch(1)
        v = QVBoxLayout()
        ext.addLayout(v, 8)
        ext.addStretch(1)
        v.setContentsMargins(20, 34, 20, 20)
        v.setSpacing(16)
        h = QHBoxLayout()
        l = QLabel()
        l.setPixmap(logo().pixmap(64, 64))
        h.addWidget(l)
        t = QVBoxLayout()
        t.addWidget(QLabel(NOM, objectName="grandtitre"))
        t.addWidget(QLabel("Ouvre un PDF, ou glisse-le dans cette fenêtre.", objectName="aide"))
        h.addSpacing(8)
        h.addLayout(t)
        h.addStretch(1)
        b = QPushButton(icone("ouvrir", "#FFFFFF"), "  Ouvrir un PDF", objectName="principal")
        b.setMinimumHeight(44)
        b.setIconSize(QSize(22, 22))
        b.clicked.connect(self.ouvrir)
        h.addWidget(b)
        v.addLayout(h)
        g = QGridLayout()
        g.setSpacing(12)
        cartes = [("editer", "Modifier le texte", lambda: self.ouvrir_puis(1, "editer")), ("organiser", "Organiser les pages", lambda: self.ouvrir_puis(3)),
                  ("fusionner", "Fusionner des PDF", self.fusionner), ("signature", "Remplir et signer", lambda: self.ouvrir_puis(5)),
                  ("surligner", "Commenter", lambda: self.ouvrir_puis(2, "surligner")), ("image", "Images en PDF", self.creer_images),
                  ("word", "Convertir", lambda: self.ouvrir_puis(4)), ("modele", "CV, lettres, factures", self.creer_modele),
                  ("ocr", "Lire un scan (OCR)", lambda: self.ouvrir_puis(4) and self.action_doc("ocr")), ("lot", "Traiter par lot", self.lot), ("etincelle", "Résumer avec l'IA", lambda: self.ouvrir_puis(9))]
        for i, (ic, t, fn) in enumerate(cartes):
            b = dessiner(QPushButton("  " + t, objectName="carte"), ic, ACCENT)
            b.setIconSize(QSize(28, 28))
            b.setMinimumHeight(66)
            b.clicked.connect(lambda _=0, fn=fn: fn())
            g.addWidget(b, i // 4, i % 4)
        v.addLayout(g)
        self.t_recents = QLabel("Fichiers récents", objectName="titre")
        v.addWidget(self.t_recents)
        self.recents = QListWidget()
        self.recents.setMinimumHeight(240)
        self.recents.itemActivated.connect(lambda i: self.ouvrir_fichier(i.data(Qt.UserRole)))
        self.recents.itemClicked.connect(lambda i: self.ouvrir_fichier(i.data(Qt.UserRole)))
        v.addWidget(self.recents, 8)
        h = QHBoxLayout()
        b = dessiner(QPushButton("  Changer de thème…"), "palette")
        b.clicked.connect(self.choisir_theme)
        h.addWidget(b)
        if sys.platform == "win32":
            b = QPushButton("Ouvrir tous mes PDF avec PDF VIP…")
            b.clicked.connect(self.par_defaut)
            h.addWidget(b)
        b = QPushButton("Mises à jour…")
        b.clicked.connect(self.mise_a_jour)
        h.addWidget(b)
        h.addStretch(1)
        h.addWidget(QLabel(f"Version {VERSION}", objectName="aide"))
        v.addLayout(h)
        v.addStretch(1)
        return z

    def choisir_theme(self):
        self.B["BoiteThemes"](self).exec()

    def changer_theme(self, nom, perso=None):
        """Applique un thème tout de suite, sans fermer les documents, et le retient."""
        self.reg.setValue("theme", json.dumps([nom, perso]))
        poser_theme(nom, perso)
        for w in QApplication.allWidgets():
            d = w.property("dessin")
            if d:
                w.setIcon(icone(*d))
        for o in self.onglets():
            o.vue.setBackgroundBrush(QColor(themes.C["toile"]))
        self.panneau._afficher()
        self.maj_visibilite()

    def par_defaut(self):
        """Windows interdit aux logiciels de se choisir eux-mêmes : on ouvre la bonne page des réglages."""
        self.confirmer("Une dernière étape dans Windows", "La page de réglages de PDF VIP va s'ouvrir. À côté de « .pdf », clique et choisis "
                       "PDF VIP, puis « Définir par défaut ».", "Ouvrir les réglages") and os.startfile("ms-settings:defaultapps?registeredAppUser=PDF%20VIP")

    # ------------------------------------------------------------ état
    @property
    def o(self):
        return self.docs.currentWidget() if self.pile.currentIndex() == 1 else None

    def onglets(self):
        return [self.docs.widget(i) for i in range(self.docs.count())]

    def maj_visibilite(self):
        if not self.docs.count():
            self.pile.setCurrentIndex(0)
        doc = self.o is not None
        self.panneau.setVisible(doc)
        for b in self.besoin_doc:
            b.setEnabled(doc)
        if not doc:
            self.recents.clear()
            for c in self.liste_recents():
                i = QListWidgetItem(icone("vierge", ACCENT), f"{os.path.basename(c)}\n{os.path.dirname(c)}")
                i.setData(Qt.UserRole, c)
                self.recents.addItem(i)
            self.t_recents.setVisible(self.recents.count() > 0)
            self.recents.setVisible(self.recents.count() > 0)
            self.setWindowTitle(NOM)
        self.maj_etat()

    def maj_etat(self):
        o = self.o
        self.b_annuler.setEnabled(bool(o and o.d.annul))
        self.b_retablir.setEnabled(bool(o and o.d.retabl))
        if o:
            self.num.blockSignals(True)
            self.num.setMaximum(o.d.doc.page_count)
            self.num.setValue(o.vue.courante + 1)
            self.num.blockSignals(False)
            self.tot.setText(f"/ {o.d.doc.page_count}")
            self.pct.setText(f"{round(o.vue.zoom * 100)} %")
        else:
            self.tot.setText("")
            self.pct.setText("")

    def maj_titre(self, o):
        i = self.docs.indexOf(o)
        t = o.nom + (" •" if o.d.modifie else "")
        self.docs.setTabText(i, t.replace("&", "&&"))
        self.docs.setTabToolTip(i, o.d.chemin or "Pas encore enregistré")
        if o is self.o:
            self.setWindowTitle(f"{t} - {NOM}")

    def dire(self, t):
        self.message.setText(t)
        QTimer.singleShot(9000, lambda: self.message.text() == t and self.message.setText(""))

    def aller_accueil(self):
        if self.o:
            self.o.vue.valider()
        self.pile.setCurrentIndex(1 if self.pile.currentIndex() == 0 and self.docs.count() else 0)
        self.maj_visibilite()

    def _onglet_change(self, *_):
        for o in self.onglets():
            if o is not self.docs.currentWidget():
                o.vue.valider()
        if self.o:
            self._menu_change()
            self.maj_titre(self.o)
        self.maj_visibilite()

    def _menu_change(self, *_):
        i = self.menus.currentIndex()
        self.ruban.setCurrentIndex(i)
        if self.o:
            self.o.vue.valider()
            grille = self.menus.tabText(i) == "Pages"
            if grille and not self.o.pile.currentIndex():
                self.o.grille.setCurrentRow(self.o.vue.courante)
            self.o.pile.setCurrentIndex(int(grille))
            self.mettre_outil("editer" if self.menus.tabText(i) == "Modifier" else self.repos)

    @property
    def repos(self):
        """Outil hors édition : la main ou la sélection, selon le dernier choisi."""
        return "main" if self.reg.value("repos", "") == "main" else "deplacer"

    def reposer(self):
        self.mettre_outil(self.repos)

    def mettre_outil(self, outil):
        if outil in ("main", "deplacer") and outil != self.repos:
            self.reg.setValue("repos", outil)
        for k, bs in self.outils.items():
            for b in bs:
                b.setChecked(k == outil)
        if not self.o:
            return
        if outil not in ("main", "deplacer") and self.o.pile.currentIndex():
            self.o.pile.setCurrentIndex(0)
        if self.o.vue.outil != outil or self.panneau.outil != outil:
            self.o.vue.choisir_outil(outil)
        self.panneau.pour(outil, self.menus.tabText(self.menus.currentIndex()) == "Commenter")
        if self.o.pile.currentIndex():
            self.panneau.titre.setText("Pages")
            self.panneau.aide.setText("Glisse les pages pour changer l'ordre. Ctrl ou Maj + clic pour en choisir plusieurs. Double-clic pour ouvrir une page.")

    # ------------------------------------------------------------ messages
    def alerte(self, t, detail=""):
        b = QMessageBox(QMessageBox.Warning, NOM, t, QMessageBox.Ok, QApplication.activeModalWidget() or self)
        if detail:
            b.setInformativeText(f"Détail : {detail[:300]}")
        b.exec()

    def confirmer(self, titre, t, ok):
        b = QMessageBox(QMessageBox.Question, NOM, titre, parent=QApplication.activeModalWidget() or self)
        b.setInformativeText(t)
        oui = b.addButton(ok, QMessageBox.AcceptRole)
        b.addButton("Annuler", QMessageBox.RejectRole)
        b.setDefaultButton(oui)
        b.exec()
        return b.clickedButton() is oui

    def demander_texte(self, titre, t, vide=False):
        b = Boite(self, titre)
        e = QPlainTextEdit(t)
        e.setMinimumHeight(130)
        b.lay.addWidget(e)
        e.setFocus()
        if b.exec() and (vide or e.toPlainText().strip()):
            return e.toPlainText()
        return None

    def demander_mdp(self, nom, raison):
        b = Boite(self, "Mot de passe", "Ouvrir")
        b.texte(f"« {nom} » : {raison}")
        e = QLineEdit(echoMode=QLineEdit.Password)
        b.lay.addWidget(e)
        e.setFocus()
        return e.text() if b.exec() else None

    def auteur(self):
        return self.reg.value("auteur", "") or os.environ.get("USERNAME", "")

    def dossier(self):
        d = self.reg.value("dossier", "")
        return d if d and os.path.isdir(d) else QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)

    def choisir_fichiers(self, filtre):
        f, _ = QFileDialog.getOpenFileNames(QApplication.activeModalWidget() or self, "Choisir", self.dossier(), filtre)
        if f:
            self.reg.setValue("dossier", os.path.dirname(f[0]))
        return f

    def choisir_image(self):
        c, _ = QFileDialog.getOpenFileName(self, "Choisir une image", self.dossier(), IMG)
        if not c:
            return None
        im = QImage(c)
        if im.isNull():
            self.alerte("Cette image n'est pas lisible.")
            return None
        with open(c, "rb") as f:
            o = f.read()
        return im, o if c.lower().endswith((".png", ".jpg", ".jpeg")) else png(im)

    def choisir_sortie(self, nom):
        c, _ = QFileDialog.getSaveFileName(self, "Enregistrer", os.path.join(self.dossier(), nom), "PDF (*.pdf)")
        if not c:
            return None
        if not c.lower().endswith(".pdf"):
            c += ".pdf"
        self.reg.setValue("dossier", os.path.dirname(c))
        return c

    # ------------------------------------------------------------ fichiers
    def liste_recents(self):
        r = self.reg.value("recents", []) or []
        return [c for c in ([r] if isinstance(r, str) else r) if os.path.exists(c)]

    def ajouter_recent(self, c):
        self.reg.setValue("recents", ([c] + [x for x in self.liste_recents() if x != c])[:12])

    def lire(self, chemin):
        """Ouvre un fichier en demandant le mot de passe au besoin. None si abandon ou échec."""
        nom, mdp, raison = os.path.basename(chemin), None, "ce PDF demande un mot de passe."
        try:
            with open(chemin, "rb") as f:
                chiffre = f.read()
            if b"Adobe.PubSec" in chiffre:
                b = self.ouvrir_chiffre(chemin)
                return m.Document(b) if b else None
        except m.Refus as x:
            self.alerte(str(x))
            return None
        except OSError:
            pass
        while True:
            try:
                with Attente():
                    return m.Document.ouvrir(chemin, mdp)
            except m.MotDePasse:
                pass
            except m.Refus as x:
                self.alerte(f"{nom}\n{x}")
                return None
            except OSError:
                self.alerte(f"Impossible de lire « {nom} ». Il a peut-être été déplacé ou est utilisé par un autre logiciel.")
                return None
            except Exception as x:
                noter_erreur()
                self.alerte(f"Impossible d'ouvrir « {nom} ».", str(x))
                return None
            mdp = self.demander_mdp(nom, raison)
            raison = "mot de passe incorrect, réessaie."
            if mdp is None:
                return None

    def ouvrir(self, *_):
        ok = False
        for c in self.choisir_fichiers("PDF et images (*.pdf *.png *.jpg *.jpeg *.bmp *.gif *.tif *.tiff *.webp)"):
            ok = self.ouvrir_fichier(c) or ok
        return ok

    def ouvrir_puis(self, menu, outil=None):
        if self.ouvrir():
            self.menus.setCurrentIndex(menu)
            if outil:
                self.mettre_outil(outil)
            return True

    def ouvrir_fichier(self, chemin):
        chemin = os.path.abspath(chemin)
        if chemin.lower().endswith(convertir.BUREAU + convertir.AUTRES):
            return self.creer_fichiers([chemin])
        for o in self.onglets():
            if o.d.chemin and os.path.normcase(o.d.chemin) == os.path.normcase(chemin):
                self.pile.setCurrentIndex(1)
                self.docs.setCurrentWidget(o)
                self._onglet_change()
                return True
        d = self.lire(chemin)
        if d is None:
            return False
        self.ajouter_recent(chemin)
        self.montrer(d, os.path.basename(chemin) if d.chemin else os.path.splitext(os.path.basename(chemin))[0] + ".pdf")
        if d.lecture_seule:
            self.dire("PDF protégé contre la modification. Pour le débloquer : Protéger > Retirer la protection.")
        return True

    def montrer(self, d, nom):
        self.pile.setCurrentIndex(1)
        o = Onglet(self, d, nom)
        self.docs.addTab(o, nom)
        self.docs.setCurrentWidget(o)
        self.maj_titre(o)
        self._onglet_change()
        QTimer.singleShot(0, o.vue.ajuster)
        return o

    def enregistrer(self, o=None):
        o = o or self.o
        if not o:
            return False
        o.vue.valider()
        return self._ecrire(o, o.d.chemin) if o.d.chemin else self.enregistrer_sous(o)

    def enregistrer_sous(self, o=None):
        o = o or self.o
        if not o:
            return False
        o.vue.valider()
        c = self.choisir_sortie(o.nom)
        return self._ecrire(o, c) if c else False

    def _ecrire(self, o, c):
        try:
            with Attente():
                o.d.enregistrer(c)
        except OSError:
            self.alerte("Impossible d'enregistrer ici. Le fichier est peut-être ouvert dans un autre logiciel, ou le dossier est protégé.\n"
                        "Essaie avec « Enregistrer sous ».")
            return False
        except Exception as x:
            noter_erreur()
            self.alerte("L'enregistrement a échoué. L'ancien fichier est intact.", str(x))
            return False
        o.nom = os.path.basename(c)
        self.ajouter_recent(c)
        self.oublier_sauvegarde(o)
        self.maj_titre(o)
        self.dire(f"Enregistré : {c}")
        return True

    def fermer(self, o):
        o.vue.valider()
        if o.d.modifie:
            self.docs.setCurrentWidget(o)
            b = QMessageBox(QMessageBox.Question, NOM, f"Enregistrer les modifications de « {o.nom} » ?", parent=self)
            e = b.addButton("Enregistrer", QMessageBox.AcceptRole)
            n = b.addButton("Ne pas enregistrer", QMessageBox.DestructiveRole)
            b.addButton("Annuler", QMessageBox.RejectRole)
            b.setDefaultButton(e)
            b.exec()
            if b.clickedButton() is e:
                if not self.enregistrer(o):
                    return False
            elif b.clickedButton() is not n:
                return False
        self.oublier_sauvegarde(o)
        self.docs.removeTab(self.docs.indexOf(o))
        o.deleteLater()
        self.maj_visibilite()
        return True

    def closeEvent(self, e):
        for o in self.onglets():
            if not self.fermer(o):
                return e.ignore()
        self.reg.setValue("geometrie", self.saveGeometry())
        e.accept()

    # -- sauvegarde automatique
    def sauvegarde_auto(self):
        for o in self.onglets():
            if o.d.modifie and o.a_sauver:
                try:
                    base = os.path.join(donnees_dir("recuperation"), o.identifiant)
                    m.ecrire(base + ".pdf", o.d.octets(garbage=0))
                    with open(base + ".json", "w", encoding="utf-8") as f:
                        json.dump(dict(nom=o.nom, chemin=o.d.chemin), f)
                    o.a_sauver = False
                except Exception:
                    noter_erreur()

    def oublier_sauvegarde(self, o):
        for ext in (".pdf", ".json"):
            try:
                os.remove(os.path.join(donnees_dir("recuperation"), o.identifiant + ext))
            except OSError:
                pass

    def recuperer(self):
        d = donnees_dir("recuperation")
        restes = [x[:-5] for x in os.listdir(d) if x.endswith(".json") and os.path.exists(os.path.join(d, x[:-5] + ".pdf"))]
        if not restes:
            return
        oui = self.confirmer("Récupérer ton travail ?", f"Le logiciel s'est arrêté sans enregistrer {len(restes)} document(s).", "Récupérer")
        for r in restes:
            base = os.path.join(d, r)
            try:
                with open(base + ".json", encoding="utf-8") as f:
                    info = json.load(f)
                if oui:
                    doc = self.lire(base + ".pdf")
                    if doc is None:
                        continue
                    doc.chemin, doc.modifie = info["chemin"], True
                    o = self.montrer(doc, info["nom"])
                    o.a_sauver = True
                    self.sauvegarde_auto()
                os.remove(base + ".pdf")
                os.remove(base + ".json")
            except Exception:
                noter_erreur()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            if u.isLocalFile():
                self.ouvrir_fichier(u.toLocalFile())

    # ------------------------------------------------------------ actions générales
    def historique(self, sens):
        if self.o:
            self.o.historique(sens)

    def zoomer(self, k):
        if self.o:
            self.o.vue.mettre_zoom(self.o.vue.zoom * k)

    def copier(self):
        if self.o and self.o.vue.selection:
            QGuiApplication.clipboard().setText(self.o.vue.selection)
            self.dire("Texte copié.")

    def chercher(self):
        o, mot = self.o, self.cherche.text().strip()
        if not o or not mot:
            return
        if o.pile.currentIndex():
            self.menus.setCurrentIndex(0)
        cle = ("rech", mot)
        nouveau = cle not in o._cache
        with Attente():
            res = o._lu(cle, lambda: m.chercher(o.d.doc, mot))
        if not res:
            o.vue.montrer_trouves([], 0)
            return self.dire(f"« {mot} » est introuvable.")
        o.rang = next((i for i, r in enumerate(res) if r[0] >= o.vue.courante), 0) if nouveau else (getattr(o, "rang", -1) + 1) % len(res)
        o.vue.montrer_trouves(res, o.rang)
        self.dire(f"Résultat {o.rang + 1} sur {len(res)}. Entrée pour le suivant.")

    def imprimer(self):
        o = self.o
        if not o:
            return
        o.vue.valider()
        doc = o.d.doc
        pr = QPrinter(QPrinter.HighResolution)
        pr.setDocName(o.nom)
        dlg = QPrintDialog(pr, self)
        dlg.setMinMax(1, doc.page_count)
        dlg.setFromTo(1, doc.page_count)
        if dlg.exec():
            a, b = (pr.fromPage(), pr.toPage()) if pr.printRange() == QPrinter.PageRange and pr.fromPage() else (1, doc.page_count)
            if pr.printRange() == QPrinter.CurrentPage:
                a = b = o.vue.courante + 1
            try:
                with Attente():
                    imprimer_pages(doc, pr, range(a - 1, min(b, doc.page_count)))
                self.dire("Envoyé à l'imprimante.")
            except Exception as x:
                noter_erreur()
                self.alerte("L'impression n'a pas marché. Vérifie l'imprimante.", str(x))

    def creer_vierge(self):
        d = m.Document()
        m.page_vierge(d.doc, 0)
        self.montrer(d, "Nouveau document.pdf")

    def creer_images(self):
        c = self.choisir_fichiers(IMG)
        if c:
            self._assembler(c, "Images.pdf")

    def fusionner(self):
        b = BoiteFusion(self)
        if self.o and self.o.d.chemin and not self.o.d.modifie:
            b.ajouter([self.o.d.chemin])
        if b.exec():
            self._assembler(b.chemins(), "Fusion.pdf")

    def _assembler(self, chemins, nom):
        docs = []
        for c in chemins:
            d = self.lire(c)
            if d is None:
                return self.dire("Opération abandonnée.")
            if d.lecture_seule:
                return self.alerte(f"« {os.path.basename(c)} » est protégé contre la modification.")
            docs.append(d.doc)
        try:
            with Attente():
                r = m.Document()
                r.doc, r.modifie = m.fusionner(docs), True
        except Exception as x:
            noter_erreur()
            return self.alerte("La fusion n'a pas marché.", str(x))
        self.montrer(r, nom)
        self.dire(f"{len(docs)} fichiers réunis. Pense à enregistrer.")

    def compresser(self, niveau):
        o = self.o
        o.vue.valider()
        if o.d.lecture_seule:
            return self.alerte("Ce PDF est protégé contre la modification.")
        try:
            with Attente():
                avant = os.path.getsize(o.d.chemin) if o.d.chemin and not o.d.modifie else len(o.d.octets())
                res = m.compresser(o.d, niveau)
        except Exception as x:
            noter_erreur()
            return self.alerte("La compression n'a pas marché sur ce PDF.", str(x))
        if len(res) >= avant * .98:
            return self.alerte("Ce PDF est déjà aussi petit que possible à ce niveau.")
        if not self.confirmer(f"{taille(avant)} → {taille(len(res))}", f"Le fichier sera {round(100 - 100 * len(res) / avant)} % plus léger. "
                              "Je l'enregistre à part, l'original ne change pas.", "Enregistrer…"):
            return
        c = self.choisir_sortie(os.path.splitext(o.nom)[0] + " - compressé.pdf")
        if c:
            if o.d.chemin and os.path.normcase(os.path.abspath(c)) == os.path.normcase(os.path.abspath(o.d.chemin)):
                return self.alerte("Choisis un autre nom, pour garder l'original.")
            self._sortie(c, res)

    def _sortie(self, c, octets):
        try:
            m.ecrire(c, octets)
        except OSError:
            return self.alerte("Impossible d'enregistrer ici. Le fichier est peut-être ouvert ailleurs.")
        self.dire(f"Enregistré : {c}")
        return True

    # ------------------------------------------------------------ pages
    def _op(self, fn, *a, **k):
        if self.o:
            self.o.vue.valider()
            return self.o.agir(fn, *a, structure=True, **k)

    def menu_pages(self, pos):
        menu = QMenu(self)
        for t, fn in (("Tourner à droite", lambda: self.tourner(90)), ("Tourner à gauche", lambda: self.tourner(-90)), ("Dupliquer", self.dupliquer),
                      ("Insérer une page vierge après", self.inserer_vierge), ("Insérer un fichier après…", self.inserer_fichier), ("Extraire…", self.extraire), ("Supprimer", self.supprimer_pages)):
            menu.addAction(t, fn)
        menu.exec(pos)

    def tourner(self, a):
        p = self.o.pages_choisies() if self.o.pile.currentIndex() else [self.o.vue.courante]
        self._op(m.tourner, p, a, choisir=p)

    def supprimer_pages(self):
        p = self.o.pages_choisies()
        if self._op(m.supprimer_pages, p):
            self.dire(f"{len(p)} page(s) supprimée(s). Ctrl+Z pour revenir en arrière.")

    def dupliquer(self):
        p = self.o.pages_choisies()
        self._op(m.dupliquer, p, choisir=[n + i for i, n in enumerate(p)])

    def inserer_vierge(self):
        n = self.o.pages_choisies()[-1]
        self._op(m.page_vierge, n + 1, n, choisir=[n + 1])

    def inserer_fichier(self):
        n = self.o.pages_choisies()[-1] + 1
        for c in reversed(self.choisir_fichiers("PDF et images (*.pdf *.png *.jpg *.jpeg *.bmp *.gif *.tif *.tiff *.webp)")):
            d = self.lire(c)
            if d and d.lecture_seule:
                self.alerte(f"« {os.path.basename(c)} » est protégé contre la modification.")
            elif d:
                self._op(m.inserer, n, d.doc, choisir=range(n, n + d.doc.page_count))

    def _libre(self):
        if self.o.d.lecture_seule:
            self.alerte("Ce PDF est protégé contre la modification.")
            return False
        self.o.vue.valider()
        return True

    def extraire(self):
        if not self._libre():
            return
        p = self.o.pages_choisies()
        c = self.choisir_sortie(f"{os.path.splitext(self.o.nom)[0]} - {len(p)} page(s).pdf")
        if c:
            with Attente():
                b = m.extraire(self.o.d.doc, p).tobytes(garbage=3, deflate=True)
            self._sortie(c, b)

    def diviser(self):
        if not self._libre():
            return
        n = self.o.d.doc.page_count
        if n < 2:
            return self.alerte("Ce document n'a qu'une page.")
        b = BoiteDivision(self, n)
        if not b.exec():
            return
        d = QFileDialog.getExistingDirectory(self, "Dans quel dossier ?", self.dossier())
        if d:
            try:
                with Attente():
                    s = m.diviser(self.o.d.doc, b.groupes, d, os.path.splitext(self.o.nom)[0])
                self.dire(f"{len(s)} fichiers créés dans {d}")
            except OSError:
                self.alerte("Impossible d'écrire dans ce dossier.")

    # ------------------------------------------------------------ remplir, signer, protéger
    def _vers_page(self):
        if self.o.pile.currentIndex():
            self.o.pile.setCurrentIndex(0)

    def ajouter_image(self):
        r = self.choisir_image()
        if r:
            self._vers_page()
            self.reposer()
            self.o.vue.deposer(*r, largeur=240)

    def fichier_signature(self):
        """Pour les lots : renvoie le chemin d'une image de signature."""
        b = BoiteSignature(self)
        if not b.exec():
            return None
        c = os.path.join(donnees_dir(), "signature-lot.png")
        b.image.save(c)
        return c

    def attente(self):
        return Attente()

    def signer(self):
        b = BoiteSignature(self)
        if b.exec():
            self._vers_page()
            self.reposer()
            self.o.vue.deposer(b.image, png(b.image), largeur=170)

    def figer(self):
        if self.confirmer("Figer le formulaire ?", "Les réponses, les commentaires et les dessins feront partie de la page et ne seront plus modifiables.", "Figer"):
            self._op(m.aplatir)

    def proteger(self):
        if not self._libre():
            return
        b = BoiteProtection(self)
        if b.exec():
            self.o.agir(lambda doc: None, pages=[])
            self.o.d.protection = b.protection
            self.dire("Protection prête. Enregistre le PDF pour l'appliquer.")

    def deproteger(self):
        o = self.o
        if not o.d.protection:
            return self.alerte("Ce PDF n'est pas protégé.")
        if o.d.lecture_seule:
            mdp = self.demander_mdp(o.nom, "il faut le mot de passe propriétaire.")
            if mdp is None:
                return
            try:
                d = m.Document(o.d._original, o.d.chemin, mdp)
            except m.MotDePasse:
                d = None
            if d is None or d.lecture_seule:
                return self.alerte("Ce n'est pas le bon mot de passe propriétaire.")
            o.d = d
        o.agir(lambda doc: None, pages=[])
        o.d.protection = None
        self.dire("Protection retirée. Enregistre le PDF pour l'appliquer.")

    def nettoyer(self):
        if self.confirmer("Effacer les informations cachées ?", "Auteur, dates, logiciel utilisé, fichiers joints et scripts seront retirés. Les pages ne changent pas.", "Effacer"):
            if self._op(m.nettoyer_infos):
                self.dire("Informations cachées effacées. Pense à enregistrer.")

    # ------------------------------------------------------------ IA
    SITES = {"claude": ("Claude", "https://claude.ai/new"), "chatgpt": ("ChatGPT", "https://chatgpt.com/")}
    DEMANDES = {"resume": "Résume ce document en français, avec les points importants d'abord.",
                "corriger": "Corrige l'orthographe, la grammaire et la ponctuation de ce texte sans changer le sens. Donne le texte corrigé, puis la liste des corrections.",
                "detecter": "Dis-moi si ce texte semble écrit par une IA ou par une personne. Donne les indices dans les deux sens, passages à l'appui, et rappelle que ce type d'estimation n'est jamais une preuve.",
                "expliquer": "Explique-moi ce document simplement, et dis-moi ce que je dois faire s'il y a des démarches ou des dates limites."}

    def ia(self, site, quoi):
        o = self.o
        o.vue.valider()
        nom, url = self.SITES[site]
        with Attente():
            t = o.vue.selection or m.texte_complet(o.d.doc)
        if not t.strip():
            return self.alerte("Ce PDF ne contient pas de texte, sans doute parce qu'il est scanné.", f"Tu peux joindre le fichier directement dans {nom}.")
        if quoi == "traduire":
            l, ok = QInputDialog.getItem(self, "Traduire", "Dans quelle langue ?", ["français", "anglais", "thaï", "espagnol", "italien", "allemand"], 0, True)
            if not ok or not l.strip():
                return
            dem = f"Traduis ce document en {l.strip()}, en gardant sa structure."
        else:
            dem = self.DEMANDES.get(quoi, "")
        QGuiApplication.clipboard().setText((dem + "\n\n" if dem else "") + "--- Document : " + o.nom + " ---\n" + t)
        webbrowser.open(url)
        self.dire(f"Texte copié ({len(t):,} caractères). Dans {nom}, colle avec Ctrl+V puis envoie.".replace(",", " ", 1))


def taille(n):
    return f"{n / 1e6:.1f} Mo".replace(".", ",") if n >= 1e6 else f"{max(1, round(n / 1e3))} Ko"


def imprimer_pages(doc, pr, pages):
    p = None
    for n in pages:
        page = doc[n]
        r = page.rect
        pr.setPageOrientation(QPageLayout.Landscape if r.width > r.height else QPageLayout.Portrait)
        if p is None:
            p = QPainter()
            if not p.begin(pr):
                raise RuntimeError("imprimante indisponible")
        else:
            pr.newPage()
        zone = pr.pageRect(QPrinter.DevicePixel)
        k = min(zone.width() / r.width, zone.height() / r.height)
        im = image_page(page, min(k, 300 / 72))
        w, h = r.width * k, r.height * k
        p.drawImage(QRectF((zone.width() - w) / 2, (zone.height() - h) / 2, w, h), im)
    if p:
        p.end()


def noter_erreur(texte=None):
    try:
        c = os.path.join(donnees_dir(), "erreurs.txt")
        if os.path.exists(c) and os.path.getsize(c) > 500_000:
            os.remove(c)
        with open(c, "a", encoding="utf-8") as f:
            f.write(time.strftime("%d/%m/%Y %H:%M:%S ") + VERSION + "\n" + (texte or traceback.format_exc()) + "\n")
    except Exception:
        pass


def filet(fen):
    """Une erreur imprévue est notée et signalée : elle ne ferme jamais le logiciel."""
    def attrape(t, v, tb):
        try:
            raise v.with_traceback(tb)
        except BaseException:
            noter_erreur()
        while QGuiApplication.overrideCursor():
            QGuiApplication.restoreOverrideCursor()
        if os.environ.get("PDFVIP_TEST"):
            traceback.print_exception(t, v, tb)
            os._exit(3)
        fen.alerte("Un imprévu est arrivé. Ton document est toujours ouvert : enregistre-le par sécurité.", str(v))
    sys.excepthook = attrape


def dessiner(w, nom, couleur="icone"):
    """Pose une icône qui suivra les changements de thème."""
    w.setProperty("dessin", [nom, couleur])
    w.setIcon(icone(nom, couleur))
    return w


def poser_theme(nom, perso=None):
    c, app = themes.appliquer(nom, perso), QApplication.instance()
    try:        # barre de titre de Windows assortie
        app.styleHints().setColorScheme(Qt.ColorScheme.Dark if c["sombre"] else Qt.ColorScheme.Light)
    except Exception:
        pass
    pal = QPalette()
    for role, k in ((QPalette.Window, "fond"), (QPalette.Base, "surface"), (QPalette.AlternateBase, "fond"), (QPalette.Button, "surface"), (QPalette.Text, "texte"), (QPalette.WindowText, "texte"),
                    (QPalette.ButtonText, "texte"), (QPalette.Highlight, "accent"), (QPalette.PlaceholderText, "texte2"), (QPalette.Link, "accent_icone")):
        pal.setColor(role, QColor(c[k]))
    pal.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
    for role in (QPalette.Text, QPalette.WindowText, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, role, QColor(c["eteint"]))
    app.setPalette(pal)
    style = STYLE
    for n, coul in (("haut", "icone"), ("bas", "icone"), ("croix", "icone"), ("coche", "#FFFFFF")):
        f = os.path.join(donnees_dir("interface"), f"{n}-{c.get(coul, coul)[1:]}.png").replace("\\", "/")
        if not os.path.exists(f):
            icone(n, coul).pixmap(48, 48).save(f)
        style = style.replace("url(@" + n + ")", f'url("{f}")')
    app.setStyleSheet(re.sub(r"@([a-z0-9_]+)", lambda x: c[x[1]], style))


def preparer(args):
    QApplication.setApplicationName(NOM)
    QLocale.setDefault(QLocale(QLocale.French, QLocale.France))
    app = QApplication(args)
    tr = QTranslator(app)       # boutons des boîtes de Windows/Qt en français
    if tr.load("qtbase_fr", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(tr)
    app.setWindowIcon(logo())
    app.setStyle("Fusion")
    try:
        nom, perso = json.loads(QSettings(NOM, NOM).value("theme", "") or "[null, null]")
        poser_theme(nom, perso)
    except Exception:
        poser_theme(themes.DEFAUT)
    return app


def main():
    if "--test" in sys.argv:
        import tests_interface
        return tests_interface.lancer()
    fichiers = [os.path.abspath(a) for a in sys.argv[1:] if not a.startswith("-")]
    app = preparer(sys.argv)
    canal = "PDFVIP-" + os.environ.get("USERNAME", os.environ.get("USER", "x"))
    s = QLocalSocket()      # déjà ouvert ? on lui passe les fichiers
    s.connectToServer(canal)
    if s.waitForConnected(400):
        s.write(json.dumps(fichiers).encode() + b"\n")
        s.waitForBytesWritten(2000)
        s.disconnectFromServer()
        return 0
    QLocalServer.removeServer(canal)
    f = Fenetre()
    filet(f)
    serveur = QLocalServer(f)

    def arrive():
        c = serveur.nextPendingConnection()

        def lire():
            if c.canReadLine():
                for x in json.loads(bytes(c.readLine()).decode()):
                    f.ouvrir_fichier(x)
                f.setWindowState(f.windowState() & ~Qt.WindowMinimized | Qt.WindowActive)
                f.raise_()
                f.activateWindow()
        c.readyRead.connect(lire)
        if c.bytesAvailable():
            lire()
    serveur.newConnection.connect(arrive)
    serveur.listen(canal)
    f.show()

    def debut():
        f.recuperer()
        for x in fichiers:
            f.ouvrir_fichier(x)
    QTimer.singleShot(0, debut)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

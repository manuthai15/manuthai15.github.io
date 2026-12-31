"""Fenêtres de la version 2 : traitement par lot, réglages d'une action, modèles, comparaison, reçus, certificats."""
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import date

import pymupdf as mu
from PySide6.QtCore import QEventLoop, QProcess, QProcessEnvironment, QRectF, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont, QGuiApplication, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import *  # noqa

import convertir
import courriel
import modeles
import moteur as m
import outils
import themes
import travail
from icones import ACCENT, icone

FILTRE_TOUT = "Fichiers pris en charge (" + " ".join("*" + e for e in convertir.ENTREES) + ")"
FILTRE_PDF = "PDF et images (*.pdf " + " ".join("*" + e for e in m.IMAGES) + ")"


# ==================================================================== travail dans un processus séparé
class Avancement(QDialog):
    def __init__(self, f, titre):
        super().__init__(f)
        self.setWindowTitle(titre)
        self.setMinimumWidth(420)
        v = QVBoxLayout(self)
        v.setContentsMargins(20, 18, 20, 16)
        self.t = QLabel("Préparation…")
        self.b = QProgressBar(maximum=1000, textVisible=False)
        v.addWidget(self.t)
        v.addWidget(self.b)
        h = QHBoxLayout()
        h.addStretch(1)
        a = QPushButton("Arrêter")
        a.clicked.connect(self.reject)
        h.addWidget(a)
        v.addLayout(h)


def executer(f, action, fichiers, options, sortie, titre, mdps=None):
    """Lance une action et attend en gardant la fenêtre vivante. Renvoie le résultat, ou None si arrêté ou échoué."""
    d = tempfile.mkdtemp(prefix="pdfvip-")
    secrets = {k: v for k, v in options.items() if k.startswith("mdp") or k == "proprio"}
    suivi = os.path.join(d, "suivi.txt")
    open(suivi, "w").close()
    with open(os.path.join(d, "travail.json"), "w", encoding="utf-8") as x:
        json.dump(dict(action=action, fichiers=fichiers, options={k: v for k, v in options.items() if k not in secrets}, sortie=sortie, suivi=suivi), x)
    p = QProcess()
    env = QProcessEnvironment.systemEnvironment()
    env.insert("PDFVIP_SECRETS", json.dumps(dict(options=secrets, fichiers=mdps or {})))
    p.setProcessEnvironment(env)
    args = ["--travail", os.path.join(d, "travail.json")]
    if getattr(sys, "frozen", False):
        p.setProgram(sys.executable)
    else:
        p.setProgram(sys.executable)
        args.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "lancer.py"))
    p.setArguments(args)
    dlg = Avancement(f, titre)
    etat = dict(pos=0, fini=None, echec=None)

    def lire():
        with open(suivi, encoding="utf-8") as x:
            x.seek(etat["pos"])
            while True:
                l = x.readline()
                if not l.endswith("\n"):
                    break
                etat["pos"] = x.tell()
                k = json.loads(l)
                if "p" in k:
                    dlg.b.setValue(int(1000 * k["p"]))
                if "t" in k:
                    dlg.t.setText(k["t"][:70])
                etat["fini"] = k.get("fini", etat["fini"])
                etat["echec"] = k.get("echec", etat["echec"])
    t = QTimer(interval=120, timeout=lire)
    fin = lambda *_: dlg.done(2)
    p.finished.connect(fin)
    p.errorOccurred.connect(fin)
    p.start()
    t.start()
    r = dlg.exec()
    t.stop()
    p.finished.disconnect()
    p.errorOccurred.disconnect()
    if p.state() != QProcess.NotRunning:
        p.kill()
        p.waitForFinished(5000)
    lire()
    shutil.rmtree(d, ignore_errors=True)
    if etat["fini"]:
        for tr in etat["fini"].get("traces", []):
            f.noter(tr)
        return etat["fini"]
    if r != 2:
        f.dire("Arrêté.")
        return None
    f.alerte("Le traitement s'est arrêté avant la fin. Tes fichiers d'origine sont intacts.", etat["echec"] or "")
    return None


def attendre(prog, args, env):
    """Lance un programme (ex. la fenêtre du scanner) sans figer l'interface. Renvoie (code, erreurs)."""
    p, boucle = QProcess(), QEventLoop()
    e = QProcessEnvironment.systemEnvironment()
    for k, v in env.items():
        e.insert(k, v)
    p.setProcessEnvironment(e)
    p.finished.connect(lambda *_: boucle.quit())
    p.errorOccurred.connect(lambda *_: boucle.quit())
    p.start(prog, args)
    if p.state() != QProcess.NotRunning:
        boucle.exec()
    return p.exitCode(), bytes(p.readAllStandardError()).decode("utf-8", "replace")


# ==================================================================== réglages fabriqués d'après la liste des actions
class Reglages(QWidget):
    def __init__(self, f, champs, serre=False):
        super().__init__()
        self.f, self.v = f, {}
        g = QFormLayout(self)
        g.setContentsMargins(0, 0, 0, 0)
        g.setRowWrapPolicy(QFormLayout.WrapLongRows if serre else QFormLayout.WrapAllRows)
        g.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        g.setVerticalSpacing(8)
        for cle, lib, genre, defaut, plus in champs:
            garde = f.reg.value(f"reglage/{cle}/{lib}", None) if genre in ("certificat", "signature") else None
            if genre == "choix":
                w = QComboBox()
                w.addItems(plus)
                w.setCurrentText(defaut)
                self.v[cle] = w.currentText
            elif genre == "entier":
                w = QSpinBox(minimum=plus[0], maximum=plus[1], value=defaut)
                self.v[cle] = w.value
            elif genre == "case":
                w = QCheckBox(lib)
                w.setChecked(defaut)
                self.v[cle] = w.isChecked
                g.addRow(w)
                continue
            elif genre == "couleur":
                w = QPushButton()
                w.c = defaut

                def peindre(w=w):
                    w.setStyleSheet(f"QPushButton{{background:{QColor.fromRgbF(*w.c).name()};min-height:16px}}")

                def choisir(_=0, w=w, peindre=peindre):
                    c = QColorDialog.getColor(QColor.fromRgbF(*w.c), self, "Couleur")
                    if c.isValid():
                        w.c = c.getRgbF()[:3]
                        peindre()
                peindre()
                w.setAutoDefault(False)
                w.clicked.connect(choisir)
                self.v[cle] = lambda w=w: w.c
            elif genre in ("image", "certificat", "signature"):
                w = QWidget()
                h = QHBoxLayout(w)
                h.setContentsMargins(0, 0, 0, 0)
                l = QLineEdit(garde if garde and os.path.exists(garde) else "", readOnly=True, placeholderText="Aucun fichier" if genre != "signature" else "Aucune signature")
                b = QPushButton("Choisir…")
                b.setAutoDefault(False)

                def prendre(_=0, l=l, genre=genre, cle=cle, lib=lib):
                    if genre == "signature":
                        c = f.fichier_signature()
                    else:
                        c, _ = QFileDialog.getOpenFileName(self, "Choisir", f.dossier(), "Images (*.png *.jpg *.jpeg)" if genre == "image" else "Certificats (*.pfx *.p12)")
                    if c:
                        l.setText(c)
                        if genre != "image":
                            f.reg.setValue(f"reglage/{cle}/{lib}", c)
                b.clicked.connect(prendre)
                h.addWidget(l, 1)
                h.addWidget(b)
                if genre == "image":
                    x = QPushButton("Retirer")
                    x.setAutoDefault(False)
                    x.clicked.connect(l.clear)
                    h.addWidget(x)
                self.v[cle] = l.text
            else:
                w = QLineEdit(defaut)
                if genre == "mdp":
                    w.setEchoMode(QLineEdit.Password)
                self.v[cle] = w.text
            g.addRow(lib, w)

    def valeurs(self):
        return {k: f() for k, f in self.v.items()}


def verifier(action, o):
    """Contrôle les réglages avant de lancer."""
    if action == "securiser":
        travail.protection(o)
    if action == "signature" and not o["image"]:
        raise m.Refus("Choisis ta signature.")
    if action == "certificat" and not o["pfx"]:
        raise m.Refus("Choisis un certificat. Pour en créer un : Protéger > Mon certificat.")
    if action == "filigrane" and not o["texte"].strip() and not o["image"]:
        raise m.Refus("Écris le texte du filigrane, ou choisis une image.")
    if action == "mot" and not o["mots"].strip():
        raise m.Refus("Écris au moins un mot.")
    if action == "entete" and not any(o[p].strip() for p in outils.POSITIONS):
        raise m.Refus("Écris au moins un texte.")
    if action == "recadrer" and not any(o[k] for k in ("Gauche", "Haut", "Droite", "Bas")):
        raise m.Refus("Indique au moins une marge à retirer.")


def fabrique_boites(Boite):
    """Les fenêtres héritent de la boîte commune définie dans app.py."""

    class BoiteAction(Boite):
        def __init__(self, f, action, ok="Appliquer"):
            t = travail.ACTIONS[action]
            super().__init__(f, t[0], ok, 520)
            self.action = action
            self.texte(t[2])
            self.r = Reglages(f, t[3], True)
            self.lay.addWidget(self.r)

        def valider(self):
            self.o = self.r.valeurs()
            try:
                verifier(self.action, self.o)
            except m.Refus as x:
                return self.f.alerte(str(x))
            self.accept()

    class BoiteLot(QDialog):
        def __init__(self, f, action="convertir"):
            super().__init__(f)
            self.f = f
            self.setWindowTitle("Traitement par lot")
            self.resize(1040, 680)
            self.setAcceptDrops(True)
            h = QHBoxLayout(self)
            h.setSpacing(16)
            self.liste = QListWidget()
            self.liste.setFixedWidth(262)
            for a in travail.LOTS:
                i = QListWidgetItem(icone(travail.ACTIONS[a][1], ACCENT), travail.ACTIONS[a][0])
                i.setData(Qt.UserRole, a)
                self.liste.addItem(i)
            h.addWidget(self.liste)
            c = QVBoxLayout()
            l = QLabel("Fichiers", objectName="titre")
            c.addWidget(l)
            self.fichiers = QListWidget()
            self.fichiers.setSelectionMode(QListWidget.ExtendedSelection)
            c.addWidget(self.fichiers, 1)
            self.nb = QLabel("Ajoute des fichiers, ou glisse-les ici.", objectName="aide")
            c.addWidget(self.nb)
            b = QHBoxLayout()
            for t, fn in (("Ajouter…", self.ajouter), ("Ajouter un dossier…", self.ajouter_dossier), ("Retirer", self.retirer)):
                x = QPushButton(t)
                x.setAutoDefault(False)
                x.clicked.connect(lambda _=0, fn=fn: fn())
                b.addWidget(x)
            b.addStretch(1)
            c.addLayout(b)
            h.addLayout(c, 1)
            d = QVBoxLayout()
            self.titre, self.aide = QLabel(objectName="titre"), QLabel(objectName="aide", wordWrap=True)
            d.addWidget(self.titre)
            d.addWidget(self.aide)
            self.zone = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
            self.zone.setObjectName("zone")
            self.zone.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            d.addWidget(self.zone, 1)
            self.b_dossier = QPushButton()
            self.b_dossier.setAutoDefault(False)
            self.b_dossier.clicked.connect(self.choisir_dossier)
            self.l_dossier = QLabel("Où ranger les résultats")
            d.addWidget(self.l_dossier)
            d.addWidget(self.b_dossier)
            self.go = QPushButton("Lancer")
            self.go.setDefault(True)
            self.go.clicked.connect(self.lancer)
            d.addWidget(self.go)
            w = QWidget()
            w.setFixedWidth(320)
            w.setLayout(d)
            d.setContentsMargins(0, 0, 0, 0)
            h.addWidget(w)
            self.sortie = f.reg.value("lot/sortie", "") or ""
            self.maj_dossier()
            self.liste.currentItemChanged.connect(lambda *_: self.changer())
            self.liste.setCurrentRow(travail.LOTS.index(action))

        @property
        def action(self):
            return self.liste.currentItem().data(Qt.UserRole)

        def changer(self):
            t = travail.ACTIONS[self.action]
            self.titre.setText(t[0])
            self.aide.setText(t[2])
            self.r = Reglages(self.f, t[3])
            self.zone.setWidget(self.r)
            sans = self.action in ("imprimer", "renommer")
            self.b_dossier.setVisible(not sans)
            self.l_dossier.setVisible(not sans)
            self.trier()

        def permis(self, c):
            return c.lower().endswith(convertir.ENTREES if self.action == "creer" else (".pdf",) + m.IMAGES if self.action not in ("imprimer", "renommer", "compresser", "securiser") else ".pdf")

        def trier(self):
            for i in range(self.fichiers.count()):
                x = self.fichiers.item(i)
                ok = self.permis(x.data(Qt.UserRole))
                x.setForeground(QColor(themes.C["texte" if ok else "eteint"]))
            n = len(self.choisis())
            self.nb.setText(f"{n} fichier(s) à traiter" + (f", {self.fichiers.count() - n} ignoré(s) pour cette action" if n < self.fichiers.count() else "") if self.fichiers.count() else "Ajoute des fichiers, ou glisse-les ici.")

        def choisis(self):
            return [c for c in (self.fichiers.item(i).data(Qt.UserRole) for i in range(self.fichiers.count())) if self.permis(c)]

        def mettre(self, chemins):
            deja = {self.fichiers.item(i).data(Qt.UserRole) for i in range(self.fichiers.count())}
            for c in chemins:
                c = os.path.abspath(c)
                if c not in deja and c.lower().endswith(convertir.ENTREES):
                    i = QListWidgetItem(icone("image" if c.lower().endswith(m.IMAGES) else "vierge"), os.path.basename(c))
                    i.setData(Qt.UserRole, c)
                    i.setToolTip(c)
                    self.fichiers.addItem(i)
                    deja.add(c)
            self.trier()

        def ajouter(self):
            self.mettre(self.f.choisir_fichiers(FILTRE_TOUT))

        def ajouter_dossier(self):
            d = QFileDialog.getExistingDirectory(self, "Quel dossier ?", self.f.dossier())
            if d:
                self.mettre(sorted((os.path.join(d, n) for n in os.listdir(d) if not n.startswith("~$")), key=lambda c: [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", c)]))

        def retirer(self):
            for i in self.fichiers.selectedItems():
                self.fichiers.takeItem(self.fichiers.row(i))
            self.trier()

        def choisir_dossier(self):
            d = QFileDialog.getExistingDirectory(self, "Où ranger les résultats ?", self.sortie or self.f.dossier())
            if d:
                self.sortie = d
                self.f.reg.setValue("lot/sortie", d)
                self.maj_dossier()

        def maj_dossier(self):
            if self.sortie and not os.path.isdir(self.sortie):
                self.sortie = ""
            t = os.path.basename(self.sortie) or self.sortie
            self.b_dossier.setText(f"Dossier : {t[:32]}" if self.sortie else "À côté des originaux (changer…)")
            self.b_dossier.setToolTip(self.sortie)

        def dragEnterEvent(self, e):
            if e.mimeData().hasUrls():
                e.acceptProposedAction()

        def dropEvent(self, e):
            self.mettre([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

        def lancer(self):
            F, a = self.choisis(), self.action
            if not F:
                return self.f.alerte("Ajoute d'abord des fichiers.")
            o = self.r.valeurs()
            try:
                verifier(a, o)
            except m.Refus as x:
                return self.f.alerte(str(x))
            if a == "renommer":
                return self.f.renommer_lot(F, o) and self.fichiers.clear()
            mdps = self.f.mots_de_passe(F)
            if mdps is None:
                return
            if a == "imprimer":
                return self.f.imprimer_lot(F, mdps)
            if a == "traduire":
                self.accept()
                return self.f.traduire_lot(F, o, self.sortie, mdps)
            r = executer(self.f, a, F, o, self.sortie or None, travail.ACTIONS[a][0], mdps)
            if r:
                BoiteBilan(self.f, r, len(F)).exec()

    class BoiteBilan(QDialog):
        def __init__(self, f, r, n):
            super().__init__(f)
            self.setWindowTitle("Terminé")
            self.setMinimumWidth(520)
            v = QVBoxLayout(self)
            v.setContentsMargins(20, 18, 20, 16)
            v.setSpacing(10)
            ok = n - len(r["erreurs"])
            v.addWidget(QLabel(f"{ok} fichier(s) sur {n} traité(s), {len(r['sorties'])} créé(s).", objectName="titre"))
            pb = [(os.path.basename(a), b, True) for a, b in r["erreurs"]] + [(os.path.basename(a), b, False) for a, b in r["avertissements"]]
            if pb:
                l = QListWidget()
                l.setWordWrap(True)
                for a, b, grave in pb:
                    i = QListWidgetItem(icone("croix" if grave else "note", "#E0605F" if grave else "#D99A22"), f"{a}\n{b}")
                    l.addItem(i)
                v.addWidget(l)
            h = QHBoxLayout()
            h.addStretch(1)
            if r["sorties"]:
                b = QPushButton("Ouvrir le dossier")
                b.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(r["sorties"][0]))))
                h.addWidget(b)
            b = QPushButton("Fermer")
            b.setDefault(True)
            b.clicked.connect(self.accept)
            h.addWidget(b)
            v.addLayout(h)

    class BoiteModele(QDialog):
        def __init__(self, f):
            super().__init__(f)
            self.f = f
            self.setWindowTitle("Modèles")
            self.resize(1060, 680)
            h = QHBoxLayout(self)
            h.setSpacing(16)
            self.liste = QListWidget()
            self.liste.setFixedWidth(210)
            self.liste.setWordWrap(True)
            for k, (t, d, _) in modeles.MODELES.items():
                i = QListWidgetItem(icone("modele", ACCENT), t)
                i.setData(Qt.UserRole, k)
                i.setToolTip(d)
                self.liste.addItem(i)
            h.addWidget(self.liste)
            v = QVBoxLayout()
            self.aide = QLabel(objectName="aide", wordWrap=True)
            v.addWidget(self.aide)
            self.zone = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
            self.zone.setObjectName("zone")
            v.addWidget(self.zone, 1)
            l = QHBoxLayout()
            l.addWidget(QLabel("Couleur"))
            self.teinte = QComboBox()
            self.teinte.addItems(list(modeles.TEINTES))
            self.teinte.currentIndexChanged.connect(lambda *_: self.minuteur.start())
            l.addWidget(self.teinte, 1)
            v.addLayout(l)
            b = QPushButton("Créer le PDF", objectName="principal")
            b.clicked.connect(self.creer)
            v.addWidget(b)
            h.addLayout(v, 1)
            self.apercu = QLabel(alignment=Qt.AlignCenter)
            self.apercu.setMinimumWidth(400)
            self.apercu.setStyleSheet(f"background:{themes.C['toile']};border-radius:8px")
            h.addWidget(self.apercu, 1)
            self.valeurs, self.w = {}, {}
            self.minuteur = QTimer(self, singleShot=True, interval=350, timeout=self.montrer)
            self.liste.currentItemChanged.connect(lambda *_: self.changer())
            self.liste.setCurrentRow(0)

        @property
        def cle(self):
            return self.liste.currentItem().data(Qt.UserRole)

        def lire(self):
            for k, w in self.w.items():
                self.valeurs[self.ancien, k] = w.text() if isinstance(w, QLineEdit) else w.toPlainText()

        def changer(self):
            if self.w:
                self.lire()
            commun = {k: v for (c, k), v in self.valeurs.items() if k in ("nom", "contact") and v}
            c = self.ancien = self.cle
            z = QWidget()
            g = QVBoxLayout(z)
            g.setContentsMargins(0, 0, 8, 0)
            self.w = {}
            for k, lib, multi, defaut in modeles.MODELES[c][2]:
                g.addWidget(QLabel(lib, wordWrap=True))
                val = self.valeurs.get((c, k), commun.get(k, defaut) if c not in ("attestation",) else defaut)
                if multi:
                    w = QPlainTextEdit(val)
                    w.setFixedHeight(128 if k in ("exp", "texte", "lignes", "noms") else 74)
                else:
                    w = QLineEdit(val)
                w.textChanged.connect(lambda *_: self.minuteur.start())
                g.addWidget(w)
                self.w[k] = w
            g.addStretch(1)
            self.aide.setText(modeles.MODELES[c][1])
            self.zone.setWidget(z)
            self.montrer()

        def document(self):
            self.lire()
            return modeles.creer(self.cle, {k: v for (c, k), v in self.valeurs.items() if c == self.cle}, self.teinte.currentText())

        def montrer(self):
            try:
                px = self.document()[0].get_pixmap(dpi=110, alpha=False)
                im = QImage(px.samples, px.width, px.height, px.stride, QImage.Format_RGB888).copy()
                self.apercu.setPixmap(QPixmap.fromImage(im).scaled(self.apercu.size() - QSize(24, 24), Qt.KeepAspectRatio, Qt.SmoothTransformation))
            except m.Refus as x:
                self.apercu.setText(str(x))

        def resizeEvent(self, e):
            super().resizeEvent(e)
            self.minuteur.start()

        def creer(self):
            try:
                self.doc = self.document()
            except m.Refus as x:
                return self.f.alerte(str(x))
            self.nom = modeles.MODELES[self.cle][0] + ".pdf"
            self.accept()

    class BoiteComparer(Boite):
        def __init__(self, f):
            super().__init__(f, "Comparer deux PDF", "Comparer", 560)
            self.texte("Le résultat montre les deux versions côte à côte : retiré en rouge, ajouté en vert.")
            g = QFormLayout()
            self.c = []
            for t in ("Version d'avant", "Version d'après"):
                w = QWidget()
                h = QHBoxLayout(w)
                h.setContentsMargins(0, 0, 0, 0)
                l = QLineEdit(readOnly=True)
                b = QPushButton("Choisir…")
                b.setAutoDefault(False)
                b.clicked.connect(lambda _=0, l=l: (lambda c: c and l.setText(c[0]))(f.choisir_fichiers(FILTRE_PDF)))
                h.addWidget(l, 1)
                h.addWidget(b)
                g.addRow(t, w)
                self.c.append(l)
            self.lay.addLayout(g)
            if f.o and f.o.d.chemin:
                self.c[0].setText(f.o.d.chemin)

        def valider(self):
            self.fichiers = [l.text() for l in self.c]
            if not all(self.fichiers) or self.fichiers[0] == self.fichiers[1]:
                return self.f.alerte("Choisis deux fichiers différents.")
            self.accept()

    class BoiteRecus(QDialog):
        COL = ("Fichier", "Date", "Commerce", "Total TTC", "TVA", "Catégorie")
        CAT = ["", "Repas", "Carburant", "Péage et parking", "Transport", "Hébergement", "Fournitures", "Téléphone", "Autre"]

        def __init__(self, f):
            super().__init__(f)
            self.f = f
            self.setWindowTitle("Assistant pour les reçus")
            self.resize(940, 560)
            v = QVBoxLayout(self)
            v.setSpacing(10)
            v.addWidget(QLabel("Ajoute des photos ou des scans de tickets. Je lis la date, le commerce, le total et la TVA. Vérifie toujours les chiffres : une photo floue peut être mal lue.", objectName="aide", wordWrap=True))
            self.t = QTableWidget(0, 6)
            self.t.setHorizontalHeaderLabels(self.COL)
            self.t.verticalHeader().hide()
            for i, w in enumerate((210, 95, 230, 100, 90, 150)):
                self.t.setColumnWidth(i, w)
            self.t.itemChanged.connect(lambda *_: self.total())
            v.addWidget(self.t, 1)
            self.somme = QLabel(objectName="titre")
            v.addWidget(self.somme)
            h = QHBoxLayout()
            for t, fn in (("Ajouter des reçus…", self.ajouter), ("Voir le reçu", self.voir), ("Retirer", lambda: (self.t.removeRow(self.t.currentRow()), self.total()))):
                b = QPushButton(t)
                b.setAutoDefault(False)
                b.clicked.connect(lambda _=0, fn=fn: fn())
                h.addWidget(b)
            h.addStretch(1)
            b = QPushButton("Réunir en un PDF")
            b.setAutoDefault(False)
            b.clicked.connect(self.reunir)
            h.addWidget(b)
            b = QPushButton("Enregistrer dans Excel…", objectName="principal")
            b.clicked.connect(self.excel)
            h.addWidget(b)
            v.addLayout(h)
            self.total()

        def ajouter(self, fichiers=None):
            F = fichiers or self.f.choisir_fichiers(FILTRE_PDF)
            mdps = self.f.mots_de_passe(F) if F else None
            if mdps is None:
                return
            r = executer(self.f, "recus", F, {}, None, "Lecture des reçus", mdps)
            if not r:
                return
            self.t.blockSignals(True)
            for x in r["lignes"]:
                n = self.t.rowCount()
                self.t.insertRow(n)
                nb = lambda y: f"{y:.2f}".replace(".", ",") if y is not None else ""
                for i, val in enumerate((os.path.basename(x["fichier"]), x["date"], x["commerce"], nb(x["total"]), nb(x["tva"]))):
                    c = QTableWidgetItem(val)
                    if i == 0:
                        c.setData(Qt.UserRole, x["fichier"])
                        c.setFlags(c.flags() & ~Qt.ItemIsEditable)
                    elif not val:
                        c.setBackground(QColor(themes.C["alerte"]))
                    if i > 2:
                        c.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    self.t.setItem(n, i, c)
                b = QComboBox()
                b.addItems(self.CAT)
                self.t.setCellWidget(n, 5, b)
            self.t.blockSignals(False)
            self.total()
            if r["erreurs"]:
                self.f.alerte("Certains fichiers n'ont pas pu être lus :\n" + "\n".join(f"{os.path.basename(a)} : {b}" for a, b in r["erreurs"][:8]))

        def lignes(self):
            r = []
            for n in range(self.t.rowCount()):
                x = [self.t.item(n, i).text() for i in range(5)]
                r.append(x[:3] + [outils.montant(x[3]) if x[3] else None, outils.montant(x[4]) if x[4] else None, self.t.cellWidget(n, 5).currentText()])
            return r

        def total(self):
            if any(self.t.item(n, i) is None for n in range(self.t.rowCount()) for i in range(5)):
                return
            L = self.lignes()
            self.somme.setText(f"{len(L)} reçu(s), total {modeles.euros(sum(x[3] or 0 for x in L))}")

        def voir(self):
            i = self.t.item(self.t.currentRow(), 0)
            if i:
                QDesktopServices.openUrl(QUrl.fromLocalFile(i.data(Qt.UserRole)))

        def reunir(self):
            if self.t.rowCount():
                F = [self.t.item(n, 0).data(Qt.UserRole) for n in range(self.t.rowCount())]
                self.accept()
                self.f._assembler(F, "Reçus.pdf")

        def excel(self, c=None):
            if not self.t.rowCount():
                return self.f.alerte("Ajoute d'abord des reçus.")
            if not c:
                c, _ = QFileDialog.getSaveFileName(self, "Enregistrer", os.path.join(self.f.dossier(), f"Reçus {date.today():%Y-%m-%d}.xlsx"), "Excel (*.xlsx)")
            if not c:
                return
            import io
            import openpyxl
            from openpyxl.styles import Font
            wb = openpyxl.Workbook()
            wb.remove(wb.active)
            L = self.lignes()
            f = travail.feuille(wb, "Reçus", [list(self.COL)] + L)
            k = len(L) + 1
            f.append(["Total", None, None, f"=SUM(D2:D{k})", f"=SUM(E2:E{k})"])
            for r in f.iter_rows(min_row=2, min_col=4, max_col=5):
                for x in r:
                    x.number_format = '#,##0.00 "€"'
            for x in f[k + 1]:
                x.font = Font(bold=True)
            b = io.BytesIO()
            wb.save(b)
            if self.f._sortie(c, b.getvalue()):
                QDesktopServices.openUrl(QUrl.fromLocalFile(c)) if not os.environ.get("PDFVIP_TEST") else None

    class BoiteCertificat(Boite):
        def __init__(self, f):
            super().__init__(f, "Créer mon certificat", "Créer")
            self.texte("Il sert à signer tes PDF et à recevoir des PDF chiffrés pour toi. C'est un certificat personnel : il prouve que le document n'a pas changé, mais ton identité n'est pas garantie par un organisme officiel. "
                       "Pour une valeur légale forte, il faut un certificat acheté chez un prestataire agréé, que tu peux aussi utiliser ici.")
            g = QFormLayout()
            self.n, self.e = QLineEdit(), QLineEdit()
            self.a, self.b = QLineEdit(echoMode=QLineEdit.Password), QLineEdit(echoMode=QLineEdit.Password)
            for t, w in (("Ton nom", self.n), ("Ton e-mail (facultatif)", self.e), ("Mot de passe", self.a), ("Répète-le", self.b)):
                g.addRow(t, w)
            self.lay.addLayout(g)

        def valider(self):
            if not self.n.text().strip() or len(self.a.text()) < 4 or self.a.text() != self.b.text():
                return self.f.alerte("Écris ton nom, et deux fois le même mot de passe (4 caractères au moins).")
            if len(self.n.text().strip()) > 64:
                return self.f.alerte("Ce nom est trop long.")
            self.accept()

    class BoiteMail(Boite):
        def __init__(self, f, nom):
            super().__init__(f, "Envoyer par mail", "Préparer le mail", 500)
            self.texte(f"Document : {nom}")
            g = QFormLayout()
            self.e, self.s = QLineEdit(placeholderText="nom@exemple.fr"), QLineEdit(os.path.splitext(nom)[0])
            self.msg = QPlainTextEdit("Bonjour,\n\nVous trouverez le document en pièce jointe.\n\nCordialement,")
            self.msg.setFixedHeight(120)
            self.par = QComboBox()
            self.par.addItem("Gmail, dans le navigateur", "gmail")
            self.par.addItem("Le logiciel de messagerie (Outlook…)", "logiciel")
            self.par.setCurrentIndex(max(0, self.par.findData(f.reg.value("mail/par", "gmail"))))
            for t, w in (("À", self.e), ("Objet", self.s), ("Message", self.msg), ("Envoyer avec", self.par)):
                g.addRow(t, w)
            self.lay.addLayout(g)
            self.aide = self.texte("")
            self.aide.setMinimumHeight(54)
            self.par.currentIndexChanged.connect(self.expliquer)
            self.expliquer()

        def expliquer(self, *_):
            self.aide.setText("Gmail va s'ouvrir avec le message déjà écrit. Clique dans le message et fais Ctrl+V : le PDF se joint tout seul. Vérifie, puis envoie."
                              if self.par.currentData() == "gmail" else "Le message va s'ouvrir avec le PDF déjà joint. Vérifie, puis envoie.")

        def valider(self):
            self.a = courriel.adresses(self.e.text())
            if self.a is None:
                return self.f.alerte("Cette adresse e-mail n'a pas l'air correcte.")
            self.f.reg.setValue("mail/par", self.par.currentData())
            self.accept()

    class BoiteEsign(Boite):
        def __init__(self, f):
            super().__init__(f, "Demander une signature", "Préparer l'envoi", 480)
            self.texte("J'enregistre une copie du PDF et j'ouvre ta messagerie avec un message tout prêt. Il te restera à joindre le fichier, que je te montre dans son dossier. La personne le signe avec PDF VIP ou n'importe quel lecteur, puis te le renvoie.")
            g = QFormLayout()
            self.n, self.e = QLineEdit(), QLineEdit()
            self.msg = QPlainTextEdit("Bonjour,\n\nPeux-tu signer le document joint et me le renvoyer ?\n\nMerci.")
            self.msg.setFixedHeight(120)
            for t, w in (("Nom de la personne", self.n), ("Son e-mail", self.e), ("Message", self.msg)):
                g.addRow(t, w)
            self.lay.addLayout(g)
            self.texte("Astuce : place d'abord une zone avec « Zone à signer », pour montrer où signer.")

        def valider(self):
            if self.e.text().strip() and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", self.e.text().strip()):
                return self.f.alerte("Cette adresse e-mail n'a pas l'air correcte.")
            self.accept()

    class Carte(QAbstractButton):
        """Aperçu miniature du logiciel dans un thème."""
        def __init__(self, nom, couleurs):
            super().__init__(toolTip=nom, checkable=True)
            self.nom, self.c = nom, couleurs
            self.setText(nom)
            self.setFixedSize(158, 128)
            self.setCursor(Qt.PointingHandCursor)

        def paintEvent(self, e):
            c, p = self.c, QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            r = QRectF(5, 5, 148, 92)
            p.setPen(Qt.NoPen)

            def boite(x, y, w, h, coul, rayon=0):
                p.setBrush(QColor(coul))
                p.drawRoundedRect(QRectF(r.x() + x, r.y() + y, w, h), rayon, rayon)
            boite(0, 0, 148, 92, c["toile"], 6)
            boite(0, 0, 148, 20, c["bandeau"], 6)
            boite(0, 10, 148, 10, c["bandeau"])
            boite(0, 18, 148, 15, c["surface"])
            boite(0, 33, 30, 59, c["fond"])
            for i in range(3):
                boite(9 + i * 21, 7, 15, 3, c["bandeau_texte"])
                boite(9 + i * 21, 23, 13, 5, c["accent_icone" if i == 0 else "icone"], 1)
            boite(9, 14, 15, 2, c["trait"])
            boite(5, 38, 20, 24, c["selection"], 2)
            boite(8, 41, 14, 18, "#FFFFFF")
            boite(8, 67, 14, 18, "#FFFFFF")
            boite(46, 40, 52, 52, "#FFFFFF")
            boite(52, 47, 30, 4, "#3A4252")
            for i in range(4):
                boite(52, 56 + i * 7, 40, 2, "#B6BDC9")
            boite(112, 33, 36, 59, c["fond"])
            boite(117, 42, 26, 9, c["accent"], 2)
            boite(117, 56, 26, 7, c["surface"], 2)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(themes.C["bord_actif"] if self.isChecked() else themes.C["bord"]), 3 if self.isChecked() else 1))
            p.drawRoundedRect(r, 6, 6)
            f = QFont(self.font())
            f.setBold(self.isChecked())
            p.setFont(f)
            p.setPen(QColor(themes.C["texte"]))
            p.drawText(QRectF(0, 100, 158, 24), Qt.AlignCenter, self.nom)

    class BoiteThemes(QDialog):
        PERSO = "Ma couleur"

        def __init__(self, f):
            super().__init__(f)
            self.f = f
            self.setWindowTitle("Thèmes")
            v = QVBoxLayout(self)
            v.setContentsMargins(20, 18, 20, 16)
            v.setSpacing(12)
            v.addWidget(QLabel("Clique sur un thème pour l'essayer tout de suite. Les pages de tes PDF gardent toujours leurs vraies couleurs.", objectName="aide", wordWrap=True))
            zone, dedans = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame, horizontalScrollBarPolicy=Qt.ScrollBarAlwaysOff), QWidget()
            zone.setAttribute(Qt.WA_StyledBackground, False)
            zone.viewport().setAutoFillBackground(False)
            dedans.setAutoFillBackground(False)
            g = QGridLayout(dedans)
            g.setContentsMargins(0, 0, 0, 0)
            g.setSpacing(8)
            self.cartes, y = {}, 0
            for famille, dans in themes.FAMILLES:
                g.addWidget(QLabel(famille, objectName="titre"), y, 0, 1, 4)
                N = [(n, x) for n, x in themes.THEMES.items() if dans(x)]
                for i, (n, x) in enumerate(N):
                    b = Carte(n, themes.calculer(*x))
                    b.clicked.connect(lambda _=0, n=n: self.prendre(n))
                    g.addWidget(b, y + 1 + i // 4, i % 4)
                    self.cartes[n] = b
                y += 1 + -(-len(N) // 4)
            zone.setWidget(dedans)
            zone.setMinimumWidth(4 * 158 + 3 * 8 + 24)
            zone.setMinimumHeight(min(600, self.screen().availableGeometry().height() - 230))
            self.zone = zone
            v.addWidget(zone, 1)
            h = QHBoxLayout()
            b = QPushButton("Choisir ma propre couleur…")
            b.setAutoDefault(False)
            b.clicked.connect(self.couleur)
            h.addWidget(b)
            self.sombre = QCheckBox("Version sombre")
            h.addWidget(self.sombre)
            h.addStretch(1)
            b = QPushButton("Fermer")
            b.setDefault(True)
            b.clicked.connect(self.accept)
            h.addWidget(b)
            v.addLayout(h)
            try:
                self.nom, self.perso = json.loads(f.reg.value("theme", "") or "[null, null]")
            except Exception:
                self.nom, self.perso = None, None
            self.nom = self.nom or themes.DEFAUT
            self.sombre.setChecked(bool(self.perso and self.perso[1]))
            self.sombre.setEnabled(bool(self.perso))
            self.sombre.toggled.connect(lambda on: self.perso and self.prendre(self.PERSO, [self.perso[0], on]))
            self.marquer()
            if self.nom in self.cartes:
                QTimer.singleShot(0, self, lambda: self.zone.ensureWidgetVisible(self.cartes[self.nom], 0, 60))

        def marquer(self):
            for n, b in self.cartes.items():
                b.setChecked(n == self.nom)
                b.update()

        def prendre(self, nom, perso=None):
            self.nom, self.perso = nom, perso
            self.sombre.setEnabled(bool(perso))
            self.f.changer_theme(nom, perso)
            self.marquer()

        def couleur(self):
            c = QColorDialog.getColor(QColor(self.perso[0] if self.perso else themes.C["accent"]), self, "Ma couleur")
            if c.isValid():
                self.prendre(self.PERSO, [c.name().upper(), self.sombre.isChecked()])

    return dict(BoiteThemes=BoiteThemes, BoiteAction=BoiteAction, BoiteLot=BoiteLot, BoiteBilan=BoiteBilan, BoiteModele=BoiteModele, BoiteComparer=BoiteComparer,
                BoiteRecus=BoiteRecus, BoiteCertificat=BoiteCertificat, BoiteEsign=BoiteEsign, BoiteMail=BoiteMail)

"""Actions de la version 2, ajoutées à la fenêtre principale."""
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.parse
import webbrowser
from datetime import date

import pymupdf as mu
from PySide6.QtCore import QMimeData, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtPrintSupport import QPrintDialog
from PySide6.QtWidgets import QFileDialog, QInputDialog, QMenu

import convertir
import courriel
import fenetres as w
import moteur as m
import outils
import travail

SCANNER = r"""
$ErrorActionPreference='Stop'
try { $d=New-Object -ComObject WIA.CommonDialog
 $i=$d.ShowAcquireImage(0,0,65536,'{B96B3CAE-0728-11D3-9D7B-0000F81EF32E}',$false,$true,$false)
 if ($i) { $i.SaveFile($env:VIP_DST) } }
catch { [Console]::Error.WriteLine('{0:X8} {1}' -f $_.Exception.HResult,$_.Exception.Message); exit 5 }
"""
BALISE = "=== FICHIER : {} ==="


class Actions2:
    B = {}      # fenêtres, remplies par app.py

    def noter(self, texte):
        from app import noter_erreur
        noter_erreur(texte)

    # ------------------------------------------------------------ mises à jour (seulement quand on clique)
    PUBLICATION = "https://api.github.com/repos/manuthai15/manuthai15.github.io/releases/tags/pdf-vip-windows"

    INSTALLATEUR = "https://github.com/manuthai15/manuthai15.github.io/releases/download/pdf-vip-windows/Installer-PDF-VIP.exe"

    def _maj_ratee(self, titre, raison):
        """Dit la vraie raison, et propose de passer par le navigateur."""
        raison = (raison.decode("utf-8", "replace") if isinstance(raison, bytes) else str(raison)).strip()[:300] or "raison inconnue"
        self.noter(f"Mise à jour : {titre} {raison}")
        if self.confirmer(titre, f"Raison : {raison}\n\nTu peux télécharger la dernière version avec ton navigateur. Ensuite, ferme PDF VIP et ouvre le fichier téléchargé.", "Télécharger avec le navigateur"):
            QDesktopServices.openUrl(QUrl(self.INSTALLATEUR))

    def mise_a_jour(self):
        import hashlib
        from app import VERSION
        with self.attente():
            code, sortie = self._telecharger(self.PUBLICATION)
        try:
            r = json.loads(sortie) if code == 0 else None
            nouvelle, fichier = derniere_version(r)
        except Exception as x:
            return self._maj_ratee("La vérification n'a pas marché", sortie if code else f"réponse inattendue de GitHub ({x!r})")
        if tuple(map(int, nouvelle.split("."))) <= tuple(map(int, VERSION.split("."))):
            return self.alerte(f"Tu as déjà la dernière version ({VERSION}).")
        if not self.confirmer(f"La version {nouvelle} est disponible", f"Tu as la {VERSION}. Je la télécharge ({fichier['size'] / 1e6:.0f} Mo), puis le logiciel se ferme et s'installe. Tes documents ouverts te seront proposés à l'enregistrement.", "Mettre à jour"):
            return
        c = os.path.join(tempfile.mkdtemp(), "Installer-PDF-VIP.exe")
        with self.attente():
            code, sortie = self._telecharger(fichier["browser_download_url"], c)
        try:
            with open(c, "rb") as f:
                bon = "sha256:" + hashlib.sha256(f.read()).hexdigest() == fichier["digest"]
        except OSError:
            bon = False
        if code or not bon:
            return self._maj_ratee("Le téléchargement est incomplet. Rien n'a changé.", sortie if code else "le fichier reçu n'est pas celui attendu")
        if self.close():
            import subprocess
            subprocess.Popen([c, "/SILENT", "/RELANCER=1"])

    @staticmethod
    def _telecharger_windows(url, vers=None):
        """Second essai avec l'outil de Windows, qui connaît ses certificats et son réseau. None s'il n'existe pas."""
        import subprocess
        curl = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "curl.exe")
        if os.name != "nt" or not os.path.exists(curl):
            return None
        r = subprocess.run([curl, "-fsSL", "--proto", "=http,https", "--connect-timeout", "30", "--max-time", "900", "-A", "PDF-VIP"] + (["-o", vers] if vers else []) + [url],
                           stdin=subprocess.DEVNULL, capture_output=True, creationflags=0x08000000)
        if r.returncode:
            raise OSError(r.stderr.decode("utf-8", "replace").strip() or f"curl {r.returncode}")
        return r.stdout

    def _telecharger(self, url, vers=None):
        """Dans un fil à part, pour garder la fenêtre vivante. Renvoie (0 si réussi, contenu)."""
        import threading
        import urllib.request
        from PySide6.QtCore import QEventLoop
        res = [1, b""]

        def faire():
            try:
                q = urllib.request.Request(url, headers={"User-Agent": "PDF-VIP"})
                with urllib.request.urlopen(q, timeout=30) as r:
                    if vers:
                        with open(vers, "wb") as f:
                            shutil.copyfileobj(r, f)
                    else:
                        res[1] = r.read()
                res[0] = 0
            except Exception as x:
                res[1] = str(x).encode()
                try:
                    r = self._telecharger_windows(url, vers)
                    if r is not None:
                        res[1] = r
                        res[0] = 0
                except Exception as y:
                    res[1] += f" / {y}".encode()
        t = threading.Thread(target=faire, daemon=True)
        t.start()
        b = QEventLoop()
        while t.is_alive():
            b.processEvents(QEventLoop.ExcludeUserInputEvents, 50)
            t.join(.03)
        return res[0], res[1]

    # ------------------------------------------------------------ sur le document ouvert
    def action_doc(self, a):
        o = self.o
        if not o:
            return
        o.vue.valider()
        if not self._libre():
            return
        champs = travail.ACTIONS[a][3]
        opts = {}
        if champs:
            b = self.B["BoiteAction"](self, a)
            if not b.exec():
                return
            opts = b.o
        if a == "ocr":
            return self.ocr(opts)
        if a == "vierges":
            with self.attente():
                n = len(outils.pages_vierges(o.d.doc))
            if not n:
                return self.dire("Aucune page vierge trouvée.")
            if not self.confirmer(f"Supprimer {n} page(s) vierge(s) ?", "Tu pourras revenir en arrière avec Ctrl+Z.", "Supprimer"):
                return
        if a == "mot" and not self.confirmer("Effacer définitivement ?", "Le texte sera supprimé du PDF, pas seulement caché.", "Effacer"):
            return
        nom = os.path.splitext(o.nom)[0]
        if o.agir(lambda d: travail.DIRECTES[a](d, opts, nom), structure=True):
            self.dire(f"{travail.ACTIONS[a][0]} : c'est fait." + (f" {o.resultat} passage(s) effacé(s)." if a == "mot" else ""))

    def copie(self, dossier, nom="document.pdf"):
        """Copie de travail du document ouvert, sans mot de passe, dans un dossier temporaire."""
        c = os.path.join(dossier, nom)
        with open(c, "wb") as f:
            f.write(self.o.d._photo())
        return c

    def ocr(self, opts):
        o, d = self.o, tempfile.mkdtemp()
        try:
            if not opts["tout"] and not any(outils.a_besoin_ocr(p) for p in o.d.doc):
                return self.alerte("Ce PDF contient déjà du texte : tu peux le chercher et le copier.\nPour le relire quand même, coche « Relire aussi les pages qui ont déjà du texte ».")
            r = w.executer(self, "ocr", [self.copie(d)], opts, d, "Lecture du texte")
            if not r:
                return
            if r["erreurs"]:
                return self.alerte(r["erreurs"][0][1])
            with open(r["sorties"][0], "rb") as f:
                b = f.read()
            if o.agir(remplacer, b, structure=True):
                self.dire("Texte reconnu : tu peux maintenant chercher, copier et convertir. Pense à enregistrer.")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def exporter(self, fmt):
        o = self.o
        o.vue.valider()
        if o.d.lecture_seule and not o.d.doc.permissions & mu.PDF_PERM_COPY:
            return self.alerte("L'auteur de ce PDF interdit la copie du contenu.")
        lib = next(k for k, v in convertir.FORMATS.items() if v == fmt)
        opts = dict(format=lib, dpi="200", ocr=True, langue="Français et anglais")
        base = os.path.splitext(o.nom)[0]
        if fmt in ("png", "jpg"):
            q, ok = QInputDialog.getItem(self, "Images", "Qualité (points par pouce)", ["100", "150", "200", "300", "600"], 2, False)
            if not ok:
                return
            opts["dpi"] = q
            dest = QFileDialog.getExistingDirectory(self, "Dans quel dossier ?", self.dossier())
        else:
            dest, _ = QFileDialog.getSaveFileName(self, "Enregistrer", os.path.join(self.dossier(), f"{base}.{fmt}"), f"{lib} (*.{fmt})")
            if dest and not dest.lower().endswith("." + fmt):
                dest += "." + fmt
        if dest:
            return self._exporter(fmt, opts, dest, base)

    def _exporter(self, fmt, opts, dest, base):
        d = tempfile.mkdtemp()
        try:
            os.mkdir(os.path.join(d, "s"))
            r = w.executer(self, "convertir", [self.copie(d, "document.pdf")], opts, os.path.join(d, "s"), "Conversion")
            if not r:
                return
            if r["erreurs"]:
                return self.alerte(r["erreurs"][0][1])
            try:
                if os.path.isdir(dest):
                    for s in r["sorties"]:
                        shutil.move(s, m.nom_libre(os.path.join(dest, os.path.basename(s).replace("document", base, 1))))
                else:
                    shutil.move(r["sorties"][0], dest)
            except OSError:
                return self.alerte("Impossible d'enregistrer ici. Le fichier est peut-être ouvert dans un autre logiciel.")
        finally:
            shutil.rmtree(d, ignore_errors=True)
        self.dire(f"Enregistré : {dest}")
        if not os.environ.get("PDFVIP_TEST") and self.confirmer("Conversion terminée", os.path.basename(dest), "Ouvrir"):
            QDesktopServices.openUrl(QUrl.fromLocalFile(dest))
        return True

    # ------------------------------------------------------------ créer
    def creer_fichiers(self, fichiers=None):
        F = fichiers or self.choisir_fichiers(w.FILTRE_TOUT)
        if not F:
            return
        d = tempfile.mkdtemp()
        try:
            r = w.executer(self, "creer", F, dict(reunir=False), d, "Création du PDF", self.mots_de_passe(F) or {})
            if not r:
                return
            for s in r["sorties"]:
                with open(s, "rb") as f:
                    x = m.Document(f.read())
                x.modifie = True
                self.montrer(x, os.path.basename(s))
            pb = r["erreurs"] + r["avertissements"]
            if pb:
                self.alerte("\n".join(f"{os.path.basename(a)} : {b}" for a, b in pb[:8]))
            return bool(r["sorties"])
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def creer_modele(self):
        b = self.B["BoiteModele"](self)
        if b.exec():
            self._nouveau(b.doc, b.nom)

    def _nouveau(self, doc, nom):
        d = m.Document()
        d.doc, d.modifie = doc, True
        return self.montrer(d, nom)

    def creer_presse_papiers(self):
        t = QGuiApplication.clipboard().text()
        if not t.strip():
            return self.alerte("Copie d'abord un texte, par exemple la réponse de Claude ou de ChatGPT.")
        morceaux = decouper(t)
        if morceaux and getattr(self, "attente_traduction", None):
            return self.finir_traduction(morceaux)
        with self.attente():
            d = outils.texte_en_pdf(t)
        self._nouveau(d, "Texte collé.pdf")
        self.dire("PDF créé avec le texte copié. Pense à enregistrer.")

    def numeriser(self):
        if sys.platform != "win32":
            return self.alerte("La numérisation marche seulement sous Windows.")
        d, pages = tempfile.mkdtemp(), []
        try:
            while True:
                c = os.path.join(d, f"{len(pages) + 1}.jpg")
                code, err = w.attendre("powershell", ["-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-Command", SCANNER], dict(VIP_DST=c))
                if code == 5 and not pages:
                    if "80210015" in err:
                        return self.alerte("Aucun scanner trouvé. Vérifie qu'il est allumé, branché et installé dans Windows.\n\nTu peux aussi scanner avec ton téléphone, puis choisir Créer > À partir d'images.")
                    if "80210064" not in err:
                        self.noter(err)
                        return self.alerte("Le scanner n'a pas répondu. Vérifie qu'il est allumé et qu'aucun autre logiciel ne l'utilise.", err[:200])
                if os.path.exists(c):
                    pages.append(c)
                elif not pages:
                    return
                if not self.confirmer(f"{len(pages)} page(s) numérisée(s)", "Mets la page suivante dans le scanner, ou choisis Annuler pour terminer.", "Page suivante"):
                    break
            self._assembler(pages, "Numérisation.pdf")
            if self.o and self.confirmer("Lire le texte de ces pages ?", "Tu pourras chercher et copier le texte (OCR).", "Lire le texte"):
                self.ocr(dict(langue="Français et anglais", tout=False))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    # ------------------------------------------------------------ outils
    def comparer(self):
        b = self.B["BoiteComparer"](self)
        if b.exec():
            self._comparer(b.fichiers)

    def _comparer(self, F):
        mdps = self.mots_de_passe(F)
        if mdps is None:
            return
        d = tempfile.mkdtemp()
        try:
            r = w.executer(self, "comparer", F, dict(noms=[os.path.basename(x) for x in F]), d, "Comparaison", mdps)
            if not r:
                return
            if r["erreurs"]:
                return self.alerte(r["erreurs"][0][1])
            with open(r["sorties"][0], "rb") as f:
                self._nouveau(mu.open(stream=f.read(), filetype="pdf"), "Comparaison.pdf")
            self.dire(f"{r['differences']} différence(s) trouvée(s).")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def recus(self):
        self.B["BoiteRecus"](self).exec()

    def lot(self, a="convertir"):
        b = self.B["BoiteLot"](self, a)
        if self.o and self.o.d.chemin and not self.o.d.modifie:
            b.mettre([self.o.d.chemin])
        b.exec()

    def mots_de_passe(self, F):
        """Demande les mots de passe des PDF protégés. None si l'utilisateur abandonne."""
        r = {}
        for f in F:
            if not f.lower().endswith(".pdf"):
                continue
            try:
                with mu.open(f) as d:
                    if not d.needs_pass:
                        continue
                    raison = "ce PDF demande un mot de passe."
                    while True:
                        p = self.demander_mdp(os.path.basename(f), raison)
                        if p is None:
                            if not self.confirmer("Passer ce fichier ?", f"« {os.path.basename(f)} » ne sera pas traité, les autres oui.", "Continuer sans lui"):
                                return None
                            break
                        if d.authenticate(p):
                            r[f] = p
                            break
                        raison = "mot de passe incorrect, réessaie."
            except Exception:
                pass
        return r

    def renommer_lot(self, F, o):
        plan, pris = [], set()
        for i, f in enumerate(F):
            dos, (nom, ext) = os.path.dirname(f), os.path.splitext(os.path.basename(f))
            titre = ""
            if "{titre}" in o["modele"]:
                try:
                    with mu.open(f) as d:
                        titre = next((l.strip() for l in d[0].get_text(sort=True).splitlines() if len(l.strip()) > 2), "")[:70]
                except Exception:
                    pass
            n = o["modele"].replace("{nom}", nom).replace("{n}", f"{o['debut'] + i:0{o['chiffres']}d}").replace("{date}", f"{date.today():%Y-%m-%d}").replace("{titre}", titre or nom)
            if o["cherche"]:
                n = n.replace(o["cherche"], o["par"])
            n = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", n).strip(" .")[:150] or nom
            c, k = os.path.join(dos, n + ext), 2
            while os.path.normcase(c) in pris or (os.path.exists(c) and c not in F):
                c, k = os.path.join(dos, f"{n} ({k}){ext}"), k + 1
            pris.add(os.path.normcase(c))
            plan.append((f, c))
        ouverts = {os.path.normcase(x.d.chemin) for x in self.onglets() if x.d.chemin}
        if any(os.path.normcase(a) in ouverts for a, _ in plan):
            return self.alerte("Un de ces fichiers est ouvert dans PDF VIP. Ferme-le d'abord.")
        ex = "\n".join(f"{os.path.basename(a)}  →  {os.path.basename(b)}" for a, b in plan[:8]) + (f"\n… et {len(plan) - 8} autres" if len(plan) > 8 else "")
        if not self.confirmer(f"Renommer {len(plan)} fichier(s) ?", ex, "Renommer"):
            return False
        faits = []      # en deux temps, pour que des noms échangés ne s'écrasent pas
        try:
            for a, b in plan:
                t = a + ".pdfvip-tmp"
                os.rename(a, t)
                faits.append([t, a, b])
            for x in faits:
                os.rename(x[0], x[2])
                x[0] = x[2]
        except OSError as e:
            for x in reversed(faits):
                try:
                    os.rename(x[0], x[1])
                except OSError:
                    pass
            self.alerte("Un fichier est utilisé ailleurs : rien n'a été renommé.", str(e))
            return False
        self.dire(f"{len(plan)} fichier(s) renommé(s).")
        return True

    def imprimer_lot(self, F, mdps):
        from app import imprimer_pages
        premier = None
        for f in F:
            try:
                premier = m.Document.ouvrir(f, mdps.get(f)).doc
                break
            except Exception:
                pass
        if premier is None:
            return self.alerte("Aucun de ces fichiers ne s'ouvre.")
        b = self.B["BoiteImpression"](self, premier, 0, len(F))
        if not b.pr or b.en_pdf:
            return self.alerte("Aucune imprimante n'est installée sur cet ordinateur.")
        if not b.exec():
            return
        pr = b.pr
        if b.systeme and not QPrintDialog(pr, self).exec():
            return
        ko = []
        for f in F:
            try:
                with self.attente():
                    d = m.Document.ouvrir(f, mdps.get(f))
                    if d.lecture_seule and not d.doc.permissions & mu.PDF_PERM_PRINT:
                        raise m.Refus("impression interdite par l'auteur")
                    pr.setDocName(os.path.basename(f))
                    imprimer_pages(d.doc, pr, b.pages(d.doc.page_count), b.options())
            except Exception as x:
                ko.append(f"{os.path.basename(f)} : {x or 'protégé par mot de passe'}")
        if ko:
            self.alerte("Non imprimés :\n" + "\n".join(ko[:10]))
        self.dire(f"{len(F) - len(ko)} fichier(s) envoyé(s) à l'imprimante.")

    def traduire_lot(self, F, o, sortie, mdps):
        T, vides = [], []
        with self.attente():
            for f in F:
                try:
                    t = m.texte_complet(m.Document.ouvrir(f, mdps.get(f)).doc)
                except Exception:
                    t = ""
                (T.append((f, t)) if t.strip() else vides.append(os.path.basename(f)))
        if not T:
            return self.alerte("Aucun texte à traduire. Si ce sont des scans, lance d'abord l'OCR par lot.")
        QGuiApplication.clipboard().setText(
            f"Traduis chaque document ci-dessous en {o['langue']}. Garde les titres, les listes et les tableaux en Markdown. Recopie exactement, sans les traduire, les lignes « {BALISE.format('…')} » avant chaque document, "
            "et ne mets rien d'autre dans ta réponse.\n\n" + "\n\n".join(BALISE.format(os.path.basename(f)) + "\n" + t for f, t in T))
        self.attente_traduction = dict(fichiers={os.path.basename(f): f for f, _ in T}, sortie=sortie)
        webbrowser.open(self.SITES[o["site"].lower()][1])
        n = sum(len(t) for _, t in T)
        self.alerte(f"Le texte de {len(T)} fichier(s) est copié et {o['site']} s'ouvre.\n\n1. Colle avec Ctrl+V et envoie.\n2. Copie toute la réponse.\n3. Reviens ici : IA > Réponse en PDF. Je crée un PDF traduit par fichier."
                    + (f"\n\nC'est long ({n:,} caractères) : si la réponse est coupée, fais-le en plusieurs fois.".replace(",", " ") if n > 60000 else "")
                    + (f"\n\nSans texte, donc laissés de côté : {', '.join(vides[:6])}" if vides else ""))

    def finir_traduction(self, morceaux):
        a, faits = self.attente_traduction, []
        try:
            with self.attente():
                for nom, t in morceaux:
                    src = a["fichiers"].get(nom)
                    if not t.strip():
                        continue
                    dos = a["sortie"] or (os.path.dirname(src) if src else self.dossier())
                    c = m.nom_libre(os.path.join(dos, re.sub(r'[<>:"/\\|?*]', "-", os.path.splitext(nom)[0]) + " - traduit.pdf"))
                    m.ecrire(c, outils.texte_en_pdf(t).tobytes(garbage=3, deflate=True))
                    faits.append(c)
        except OSError:
            return self.alerte("Impossible d'enregistrer dans ce dossier.")
        manque = [n for n in a["fichiers"] if n not in {x for x, _ in morceaux}]
        self.attente_traduction = None if not manque else a
        self.B["BoiteBilan"](self, dict(sorties=faits, erreurs=[[n, "Absent de la réponse collée."] for n in manque], avertissements=[]), len(faits) + len(manque)).exec()

    # ------------------------------------------------------------ formulaires
    def nouveau_champ(self, n, genre, r):
        g = genre[2:]
        if g == "signature":
            qui, ok = QInputDialog.getText(self, "Zone à signer", "Qui doit signer ? (facultatif)")
            if ok:
                self.o.agir(outils.zone_signature, n, r, qui.strip(), pages=[n])
            return
        nom, ok = QInputDialog.getText(self, "Nouveau champ", "Nom du champ", text={"case": "Case", "liste": "Choix"}.get(g, "Texte"))
        if not ok or not nom.strip():
            return
        choix = []
        if g == "liste":
            t = self.demander_texte("Choix possibles (un par ligne)", "Oui\nNon")
            choix = [x.strip() for x in (t or "").split("\n") if x.strip()]
            if not choix:
                return
        self.o.agir(outils.ajouter_champ, n, g, r, nom.strip(), choix, pages=[n])

    def menu_champ(self, n, c, glob):
        menu = QMenu(self)
        a = menu.addAction("Renommer le champ…")
        b = menu.addAction("Supprimer le champ")
        x = menu.exec(glob)
        if x == b:
            self.o.agir(outils.supprimer_champ, n, c["xref"], pages=[n])
        elif x == a:
            nom, ok = QInputDialog.getText(self, "Renommer", "Nom du champ", text=c["nom"])
            if ok and nom.strip():
                self.o.agir(outils.renommer_champ, n, c["xref"], nom.strip(), pages=[n])

    def demander_signature(self):
        if not self._libre():
            return
        b = self.B["BoiteEsign"](self)
        if not b.exec():
            return
        c = self.choisir_sortie(os.path.splitext(self.o.nom)[0] + " - à signer.pdf")
        if not c or not self._sortie(c, self.o.d.octets()):
            return
        nom = b.n.text().strip()
        corps = b.msg.toPlainText()
        if nom:
            corps = corps.replace("Bonjour,", f"Bonjour {nom},", 1)
        QDesktopServices.openUrl(QUrl("mailto:" + urllib.parse.quote(b.e.text().strip()) + "?subject=" + urllib.parse.quote("Document à signer : " + os.path.splitext(self.o.nom)[0]) + "&body=" + urllib.parse.quote(corps.replace("\n", "\r\n"))))
        self.montrer_fichier(c)
        self.dire("Joins le fichier affiché à ton message, puis envoie.")

    def envoyer_mail(self):
        o = self.o
        if not o:
            return
        o.vue.valider()
        nom = o.nom if o.nom.lower().endswith(".pdf") else os.path.splitext(o.nom)[0] + ".pdf"
        b = self.B["BoiteMail"](self, nom)
        if not b.exec():
            return
        c = os.path.join(tempfile.mkdtemp(prefix="pdfvip-mail-"), re.sub(r'[<>:"/\\|?*]', "-", nom))
        try:
            with self.attente():        # une copie, avec les derniers changements : l'original n'est pas touché
                if o.d.chemin and not o.d.modifie and os.path.exists(o.d.chemin) and o.d.chemin.lower().endswith(".pdf"):
                    shutil.copyfile(o.d.chemin, c)       # garde les signatures par certificat
                else:
                    m.ecrire(c, o.d.octets())
        except Exception as x:
            return self.alerte("Impossible de préparer le document pour l'envoi.", str(x))
        t = (b.a, b.s.text().strip(), b.msg.toPlainText())
        if b.par.currentData() == "gmail":
            self._copier_fichier(c)
            if not self._ouvrir_lien(courriel.lien_gmail(*t)):
                return self.alerte("Impossible d'ouvrir ton navigateur.")
            return self.dire("Dans Gmail, clique dans le message et fais Ctrl+V pour joindre le PDF.")
        if not courriel.logiciel_present():
            return self._mail_a_la_main(t, c)
        self.dire("J'ouvre ta messagerie…")
        self._suivre_mail(courriel.ouvrir_logiciel(*t, c), t, c)

    def _suivre_mail(self, fini, t, c):
        if not fini:
            return QTimer.singleShot(300, lambda: self._suivre_mail(fini, t, c))
        if fini[0] not in (0, courriel.ANNULE):
            self._mail_a_la_main(t, c)

    def _mail_a_la_main(self, t, c):
        """La messagerie n'accepte pas la pièce jointe : message prêt, et le PDF à coller."""
        self._copier_fichier(c)
        if not self._ouvrir_lien(courriel.lien_mailto(*t)):
            return self.alerte("Aucun logiciel de messagerie n'est réglé sur cet ordinateur. Choisis plutôt Gmail.")
        self.dire("Dans le message, fais Ctrl+V pour joindre le PDF.")

    def _copier_fichier(self, c):
        d = QMimeData()
        d.setUrls([QUrl.fromLocalFile(c)])
        QGuiApplication.clipboard().setMimeData(d)

    def _ouvrir_lien(self, u):
        return QDesktopServices.openUrl(QUrl.fromEncoded(u.encode()))

    def montrer_fichier(self, c):
        if sys.platform == "win32":
            import subprocess
            subprocess.Popen(f'explorer /select,"{os.path.normpath(c)}"')

    # ------------------------------------------------------------ certificats
    def mon_certificat(self):
        import certificats
        b = self.B["BoiteCertificat"](self)
        if not b.exec():
            return
        c, _ = QFileDialog.getSaveFileName(self, "Où garder ton certificat ?", os.path.join(self.dossier(), f"Certificat {b.n.text().strip()}.pfx"), "Certificat (*.pfx)")
        if not c:
            return
        if not c.lower().endswith(".pfx"):
            c += ".pfx"
        with self.attente():
            pub = certificats.creer(b.n.text().strip(), b.e.text().strip(), b.a.text(), c)
        self.reg.setValue("reglage/pfx/Certificat (.pfx ou .p12)", c)
        self.alerte(f"Certificat créé.\n\n« {os.path.basename(c)} » : garde-le pour toi, avec son mot de passe.\n« {os.path.basename(pub)} » : donne celui-ci aux personnes qui veulent t'envoyer un PDF chiffré.")

    def signer_certificat(self):
        o = self.o
        if not self._libre():
            return
        b = self.B["BoiteAction"](self, "certificat", "Signer")
        if not b.exec():
            return
        c = self.choisir_sortie(os.path.splitext(o.nom)[0] + " - signé.pdf")
        if c:
            self._signer_certificat(b.o, c)

    def _signer_certificat(self, opt, c):
        import certificats
        o = self.o
        if o.d.chemin and os.path.normcase(os.path.abspath(c)) == os.path.normcase(os.path.abspath(o.d.chemin)):
            return self.alerte("Choisis un autre nom, pour garder l'original.")
        try:
            with self.attente():
                if o.d.chemin and not o.d.modifie:       # garde les signatures déjà présentes
                    with open(o.d.chemin, "rb") as f:
                        b = f.read()
                else:
                    b = o.d.octets()
                pw = (o.d.protection or {}).get("owner")
                r = certificats.signer(b, opt["pfx"], opt["mdpcert"], opt["visible"], -1, opt["raison"], pw)
        except m.Refus as x:
            return self.alerte(str(x))
        except Exception as x:
            self.noter(None)
            return self.alerte("La signature n'a pas marché sur ce PDF.", str(x))
        if self._sortie(c, r):
            self.ouvrir_fichier(c)
            self.dire("Signé. Toute modification rendra la signature invalide.")
            return True

    def verifier_signatures(self):
        import certificats
        o = self.o
        if not o.d.signe_numeriquement and not o.d.chemin:
            return self.alerte("Ce PDF ne contient pas de signature électronique.")
        try:
            with self.attente():
                if o.d.chemin:
                    with open(o.d.chemin, "rb") as f:
                        b = f.read()
                else:
                    b = o.d.octets()
                L = certificats.verifier(b, (o.d.protection or {}).get("owner"))
        except Exception as x:
            self.noter(None)
            return self.alerte("Impossible de lire les signatures de ce PDF.", str(x))
        if not L:
            return self.alerte("Ce PDF ne contient pas de signature électronique.")
        self.alerte("\n\n".join(f"{n}{f', le {d:%d/%m/%Y à %H:%M}' if d else ''}\n" + ("Intacte : le document n'a pas changé depuis." if ok and tout else "Intacte, mais des éléments ont été ajoutés après cette signature." if ok
                    else "INVALIDE : le document a été modifié ou la signature est abîmée.") for n, d, ok, tout in L) + "\n\nJe vérifie que le contenu n'a pas changé, pas l'identité du signataire auprès d'un organisme.")

    def chiffrer_certificat(self):
        import certificats
        if not self._libre():
            return
        F, _ = QFileDialog.getOpenFileNames(self, "Certificats (.cer) des personnes autorisées, y compris le tien", self.dossier(), "Certificats (*.cer *.crt *.pem *.der)")
        if not F:
            return
        c = self.choisir_sortie(os.path.splitext(self.o.nom)[0] + " - chiffré.pdf")
        if not c:
            return
        try:
            with self.attente():
                r = certificats.chiffrer(self.o.d._photo(), F)
        except Exception as x:
            self.noter(None)
            return self.alerte("Le chiffrement n'a pas marché. Vérifie les certificats choisis.", str(x))
        if self._sortie(c, r):
            self.dire(f"Chiffré pour {len(F)} personne(s) : {c}")

    def ouvrir_chiffre(self, chemin):
        """PDF chiffré pour un certificat : renvoie les octets déchiffrés, ou None."""
        import certificats
        p = self.reg.value("reglage/pfx/Certificat (.pfx ou .p12)", "") or ""
        if not os.path.exists(p):
            p, _ = QFileDialog.getOpenFileName(self, "Ce PDF est chiffré : choisis ton certificat", self.dossier(), "Certificats (*.pfx *.p12)")
        if not p:
            return None
        raison = f"mot de passe du certificat « {os.path.basename(p)} »."
        while True:
            mdp = self.demander_mdp(os.path.basename(chemin), raison)
            if mdp is None:
                return None
            try:
                with open(chemin, "rb") as f:
                    return certificats.dechiffrer(f.read(), p, mdp)
            except m.Refus as x:
                raison = str(x)
                if "pas été chiffré" in raison:
                    self.alerte(raison)
                    self.reg.remove("reglage/pfx/Certificat (.pfx ou .p12)")
                    return None


def remplacer(doc, octets):
    """Remplace tout le contenu d'un document ouvert (utilisé après l'OCR)."""
    with mu.open(stream=octets, filetype="pdf") as s:
        toc, meta = s.get_toc(False), s.metadata
        n = doc.page_count
        doc.insert_pdf(s)
        doc.delete_pages(range(n))
        if toc:
            doc.set_toc(toc)
        doc.set_metadata({k: v for k, v in meta.items() if k not in ("format", "encryption")})


def decouper(t):
    b = re.split(r"^\W*===\s*FICHIER\s*:\s*(.+?)\s*===\W*$", t, flags=re.M)
    return [(b[i], b[i + 1].strip().strip("`").strip()) for i in range(1, len(b) - 1, 2)]


def derniere_version(r):
    """(numéro, fichier) d'après la page de publication."""
    v = re.search(r"(\d+(?:\.\d+)+)", r["name"])[1]
    return v, next(a for a in r["assets"] if a["name"] == "Installer-PDF-VIP.exe")

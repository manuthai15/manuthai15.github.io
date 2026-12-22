"""Liste des actions (seules ou par lot) et processus séparé qui les exécute : l'interface reste fluide et un PDF abîmé ne peut pas la bloquer."""
import json
import os
import sys
import traceback

import pymupdf as mu

import convertir
import moteur as m
import outils as u

NOIR, BLEU, ROUGE = (0, 0, 0), (.12, .31, .62), (.78, .16, .16)
# clé -> (titre, icône, description, réglages (clé, libellé, genre, défaut, complément), suffixe du fichier produit)
ACTIONS = {
    "convertir": ("Convertir", "extraire", "Transforme chaque PDF dans le format choisi.", [
        ("format", "Format", "choix", "Word (.docx)", list(convertir.FORMATS)), ("dpi", "Qualité des images", "choix", "200", ["100", "150", "200", "300", "600"]),
        ("ocr", "Lire le texte des pages scannées", "case", True, None), ("langue", "Langue des pages scannées", "choix", "Français et anglais", list(u.LANGUES))], ""),
    "creer": ("Créer des PDF", "nouveau", "Transforme des fichiers Word, Excel, PowerPoint, images, textes ou pages web en PDF.", [("reunir", "Tout réunir dans un seul PDF", "case", False, None)], ""),
    "ocr": ("OCR (texte des scans)", "chercher", "Rend les pages scannées cherchables et copiables, sans changer leur aspect.", [
        ("langue", "Langue du document", "choix", "Français et anglais", list(u.LANGUES)), ("tout", "Relire aussi les pages qui ont déjà du texte", "case", False, None)], " - OCR"),
    "compresser": ("Compresser", "compresser", "Allège les PDF en gardant leur texte.", [("niveau", "Niveau", "choix", list(m.NIVEAUX)[1], list(m.NIVEAUX))], " - compressé"),
    "imprimer": ("Imprimer", "imprimer", "Envoie tous les fichiers à l'imprimante, l'un après l'autre.", [], ""),
    "securiser": ("Sécuriser", "cadenas", "Protège tous les fichiers avec le même mot de passe (AES 256 bits).", [
        ("mdp", "Mot de passe pour ouvrir", "mdp", "", None), ("proprio", "Mot de passe propriétaire (facultatif)", "mdp", "", None),
        ("imprimer", "Autoriser l'impression", "case", True, None), ("copier", "Autoriser la copie", "case", True, None), ("modifier", "Autoriser les modifications", "case", True, None)], " - protégé"),
    "diviser": ("Diviser", "diviser", "Coupe chaque PDF en plusieurs fichiers.", [("pages", "Pages par fichier", "entier", 1, (1, 5000))], ""),
    "signature": ("Signer", "signature", "Pose l'image de ta signature sur tous les fichiers.", [
        ("image", "Signature", "signature", "", None), ("pages", "Où", "choix", "Dernière page", ["Dernière page", "Première page", "Toutes les pages"]),
        ("position", "Position", "choix", "En bas à droite", u.POSITIONS), ("largeur", "Largeur (mm)", "entier", 50, (10, 190))], " - signé"),
    "bates": ("Numérotation Bates", "bates", "Numérote toutes les pages à la suite, d'un fichier à l'autre.", [
        ("prefixe", "Avant le numéro", "texte", "", None), ("debut", "Premier numéro", "entier", 1, (0, 99999999)), ("chiffres", "Nombre de chiffres", "entier", 6, (1, 12)), ("suffixe", "Après le numéro", "texte", "", None),
        ("position", "Position", "choix", "En bas à droite", u.POSITIONS), ("taille", "Taille", "entier", 9, (5, 40)), ("couleur", "Couleur", "couleur", NOIR, None)], " - numéroté"),
    "entete": ("En-tête et pied de page", "entete", "Tu peux écrire {page}, {total}, {date} et {nom} : ils seront remplacés.", [
        *[(p, p, "texte", "{page} / {total}" if p == "En bas au centre" else "", None) for p in u.POSITIONS], ("taille", "Taille", "entier", 9, (5, 40)), ("marge", "Distance du bord (mm)", "entier", 10, (3, 60)),
        ("debut", "Numéro de la première page", "entier", 1, (0, 9999)), ("sauter", "Pages à sauter au début", "entier", 0, (0, 999)), ("couleur", "Couleur", "couleur", (.25, .29, .36), None)], " - en-tête"),
    "filigrane": ("Filigrane", "filigrane", "Texte ou image en transparence sur chaque page.", [
        ("texte", "Texte", "texte", "CONFIDENTIEL", None), ("image", "Ou une image", "image", "", None), ("taille", "Taille", "entier", 72, (8, 300)), ("angle", "Inclinaison (degrés)", "entier", 45, (-90, 90)),
        ("opacite", "Opacité (%)", "entier", 18, (3, 100)), ("couleur", "Couleur", "couleur", ROUGE, None)], " - filigrane"),
    "fond": ("Arrière-plan", "fond", "Couleur ou image derrière le contenu. Invisible sur les pages scannées, qui sont déjà opaques.", [
        ("couleur", "Couleur", "couleur", (1, .98, .9), None), ("image", "Ou une image", "image", "", None)], " - arrière-plan"),
    "vierges": ("Supprimer les pages vierges", "vierge", "Retire les pages blanches, même scannées.", [], " - sans pages vierges"),
    "recadrer": ("Recadrer", "recadrer", "Retire des marges sur toutes les pages.", [(k, f"{k} (mm)", "entier", 0, (0, 400)) for k in ("Gauche", "Haut", "Droite", "Bas")], " - recadré"),
    "donnees": ("Extraire des données", "tableau", "Range tout dans un fichier Excel.", [("quoi", "Quoi", "choix", "Réponses des formulaires", ["Réponses des formulaires", "Tableaux", "Dates, montants, e-mails, téléphones"])], ""),
    "traduire": ("Traduire", "bulle", "Prépare le texte de tous les fichiers pour l'IA, puis fabrique un PDF traduit par fichier.", [
        ("langue", "Vers", "texte", "français", None), ("site", "Avec", "choix", "Claude", ["Claude", "ChatGPT"])], " - traduit"),
    "renommer": ("Renommer", "texte", "Tu peux écrire {nom} (nom actuel), {n} (numéro), {date} et {titre} (première ligne du PDF).", [
        ("modele", "Nouveau nom", "texte", "{nom} - {n}", None), ("debut", "Premier numéro", "entier", 1, (0, 99999)), ("chiffres", "Nombre de chiffres", "entier", 2, (1, 8)),
        ("cherche", "Remplacer (facultatif)", "texte", "", None), ("par", "Par", "texte", "", None)], ""),
    "mot": ("Caviarder un mot", "caviarder", "Efface pour de bon un mot ou une phrase partout où il apparaît.", [("mots", "Mots à effacer (séparés par une virgule)", "texte", "", None)], " - caviardé"),
    "infos": ("Effacer les infos cachées", "balai", "Retire auteur, dates, pièces jointes et scripts.", [], " - nettoyé"),
    "certificat": ("Signer avec un certificat", "certificat", "Signature électronique avec ton certificat .pfx, vérifiable et qui révèle toute modification.", [
        ("pfx", "Certificat (.pfx ou .p12)", "certificat", "", None), ("mdpcert", "Mot de passe du certificat", "mdp", "", None), ("visible", "Montrer la signature sur la dernière page", "case", True, None), ("raison", "Motif (facultatif)", "texte", "", None)], " - signé"),
}
LOTS = ["convertir", "creer", "ocr", "compresser", "imprimer", "securiser", "diviser", "signature", "certificat", "bates", "entete", "vierges", "traduire", "fond", "filigrane", "donnees", "recadrer", "renommer", "mot", "infos"]


def caviarder_mots(doc, o):
    mots = [x.strip() for x in o["mots"].split(",") if x.strip()]
    if not mots:
        raise m.Refus("Écris au moins un mot.")
    n = 0
    for p in range(doc.page_count):
        rs = []
        for x in mots:
            for r in doc[p].search_for(x):
                h = r.height * .22        # l'interligne serré ne doit pas emporter les lignes voisines
                r = r + (0, h, 0, -h) if r.width >= r.height or len(x) == 1 else r
                rs.append(m.vers_vue(doc[p], r))
        if rs:
            m.caviarder(doc, p, rs)
            n += len(rs)
    if not n:
        raise m.Refus("Ce mot n'apparaît pas dans le PDF.")
    return n


# actions qui modifient directement un document ouvert : f(document pymupdf, réglages, nom)
DIRECTES = {
    "bates": lambda d, o, nom: u.bates(d, o), "entete": u.entete, "filigrane": lambda d, o, nom: u.filigrane(d, o), "fond": lambda d, o, nom: u.fond(d, o),
    "vierges": lambda d, o, nom: u.supprimer_vierges(d), "infos": lambda d, o, nom: m.nettoyer_infos(d), "mot": lambda d, o, nom: caviarder_mots(d, o),
    "signature": lambda d, o, nom: u.signer_image(d, o), "recadrer": lambda d, o, nom: m.recadrer(d, range(d.page_count), [o[k] * u.MM for k in ("Gauche", "Haut", "Droite", "Bas")]),
}


def protection(o):
    a, p = o["mdp"], o["proprio"]
    if not a and not p:
        raise m.Refus("Écris un mot de passe.")
    if o["imprimer"] and o["copier"] and o["modifier"]:
        perm = -4
    else:
        if not p or p == a:
            raise m.Refus("Pour limiter les droits, il faut un mot de passe propriétaire différent de celui pour ouvrir.")
        perm = mu.PDF_PERM_ACCESSIBILITY | (mu.PDF_PERM_PRINT | mu.PDF_PERM_PRINT_HQ if o["imprimer"] else 0) | (mu.PDF_PERM_COPY if o["copier"] else 0) | (
            mu.PDF_PERM_MODIFY | mu.PDF_PERM_ANNOTATE | mu.PDF_PERM_FORM | mu.PDF_PERM_ASSEMBLE if o["modifier"] else 0)
    return dict(user=a, owner=p or a, perm=perm)


class Moteur:
    def __init__(self, job, secrets, dire):
        self.j, self.dire = job, dire
        self.o = dict(job["options"], **secrets.get("options", {}))
        self.mdp = secrets.get("fichiers", {})
        self.res = dict(sorties=[], erreurs=[], avertissements=[], lignes=[])
        self.numero = None

    def sortie(self, chemin, suffixe=None, ext=".pdf"):
        d = self.j["sortie"] or os.path.dirname(chemin)
        s = ACTIONS[self.j["action"]][4] if suffixe is None else suffixe
        return m.nom_libre(os.path.join(d, os.path.splitext(os.path.basename(chemin))[0] + s + ext))

    def ecrire(self, c, b):
        m.ecrire(c, b)
        self.res["sorties"].append(c)

    def executer(self):
        a, F = self.j["action"], self.j["fichiers"]
        self.avant = getattr(self, "avant_" + a, lambda: None)()
        for i, f in enumerate(F):
            self.dire(p=i / len(F), t=os.path.basename(f))
            self.i, self.n = i, len(F)
            try:
                getattr(self, "f_" + a, self.f_directe)(f)
            except m.MotDePasse:
                self.res["erreurs"].append([f, "Protégé par mot de passe."])
            except m.Refus as x:
                self.res["erreurs"].append([f, str(x)])
            except MemoryError:
                self.res["erreurs"].append([f, "Fichier trop gros pour la mémoire de l'ordinateur."])
            except PermissionError:
                self.res["erreurs"].append([f, "Fichier ouvert ailleurs, ou dossier protégé."])
            except Exception as x:
                self.res["erreurs"].append([f, f"Fichier abîmé ou non pris en charge ({x})."[:300]])
                self.res.setdefault("traces", []).append(traceback.format_exc())
        getattr(self, "apres_" + a, lambda: None)()
        return self.res

    def suivi(self, i, n):
        self.dire(p=(self.i + i / max(1, n)) / self.n)

    def lire(self, f, ecrire=True):
        d = m.Document.ouvrir(f, self.mdp.get(f))
        if ecrire and d.lecture_seule:
            raise m.Refus("Protégé contre la modification.")
        return d

    def f_directe(self, f):
        d = self.lire(f)
        if d.signe_numeriquement:
            self.res["avertissements"].append([f, "Contenait une signature électronique : elle n'est plus valable sur la copie modifiée."])
        nom = os.path.splitext(os.path.basename(f))[0]
        DIRECTES[self.j["action"]](d.doc, self.o, nom)
        self.ecrire(self.sortie(f), d.octets())

    def f_bates(self, f):
        d = self.lire(f)
        self.numero = u.bates(d.doc, self.o, self.numero)
        self.ecrire(self.sortie(f), d.octets())

    def f_ocr(self, f):
        d = self.lire(f)
        n = u.ocr(d.doc, u.LANGUES[self.o["langue"]], self.o["tout"], self.suivi)
        if not n:
            self.res["avertissements"].append([f, "Contenait déjà du texte, copié tel quel."])
        self.ecrire(self.sortie(f), d.octets())

    def f_convertir(self, f):
        d = self.lire(f, False)
        if not d.doc.permissions & mu.PDF_PERM_COPY and d.lecture_seule:
            raise m.Refus("Son auteur interdit la copie du contenu.")
        fmt = convertir.FORMATS[self.o["format"]]
        doc = d.doc
        if self.o["ocr"] and fmt not in ("png", "jpg") and any(u.a_besoin_ocr(p) for p in doc):
            u.ocr(doc, u.LANGUES[self.o["langue"]], False, lambda i, n: self.suivi(i / 2, n))
            if fmt in ("docx", "epub", "rtf"):
                doc = _texte_visible(doc)
        self.res["sorties"] += convertir.convertir(doc, fmt, self.j["sortie"] or os.path.dirname(f), os.path.splitext(os.path.basename(f))[0], int(self.o["dpi"]), self.suivi)

    def avant_creer(self):
        self.docs = []

    def f_creer(self, f):
        if f.lower().endswith(".pdf"):
            d, av = self.lire(f).doc, None
        else:
            d, av = convertir.vers_pdf(f)
        if av:
            self.res["avertissements"].append([f, av])
        if self.o["reunir"]:
            self.docs.append(d)
        else:
            self.ecrire(self.sortie(f), d.tobytes(garbage=3, deflate=True))

    def apres_creer(self):
        if self.docs:
            d = self.j["sortie"] or os.path.dirname(self.j["fichiers"][0])
            self.ecrire(m.nom_libre(os.path.join(d, "Documents réunis.pdf")), m.fusionner(self.docs).tobytes(garbage=3, deflate=True))

    def f_compresser(self, f):
        d = self.lire(f)
        b, n = m.compresser(d, self.o["niveau"]), os.path.getsize(f)
        if len(b) >= n:
            self.res["avertissements"].append([f, "Déjà aussi léger que possible, copié tel quel."])
            with open(f, "rb") as x:
                b = x.read()
        self.ecrire(self.sortie(f), b)

    def f_securiser(self, f):
        d = self.lire(f)
        d.protection = protection(self.o)
        self.ecrire(self.sortie(f), d.octets())

    def f_diviser(self, f):
        d, k = self.lire(f), self.o["pages"]
        n = d.doc.page_count
        self.res["sorties"] += m.diviser(d.doc, [list(range(i, min(n, i + k))) for i in range(0, n, k)], self.j["sortie"] or os.path.dirname(f), os.path.splitext(os.path.basename(f))[0])

    def f_certificat(self, f):
        import certificats
        d = self.lire(f)
        with open(f, "rb") as x:
            b = x.read()
        if not self.o["pfx"]:
            raise m.Refus("Choisis un certificat.")
        self.ecrire(self.sortie(f), certificats.signer(b if f.lower().endswith(".pdf") else d.octets(), self.o["pfx"], self.o["mdpcert"], self.o["visible"], -1, self.o["raison"], self.mdp.get(f)))

    def avant_donnees(self):
        import openpyxl
        self.wb = openpyxl.Workbook()
        self.wb.remove(self.wb.active)
        self.rangs, self.cols = [], []

    def f_donnees(self, f):
        d = self.lire(f, False)
        if d.lecture_seule and not d.doc.permissions & mu.PDF_PERM_COPY:
            raise m.Refus("Son auteur interdit la copie du contenu.")
        d, nom, q = d.doc, os.path.basename(f), self.o["quoi"]
        if any(u.a_besoin_ocr(p) for p in d) and not q.startswith("Réponses"):
            u.ocr(d, suivi=self.suivi)
        if q.startswith("Réponses"):
            r = u.donnees_formulaire(d)
            if not r:
                raise m.Refus("Ce PDF n'a pas de champs de formulaire.")
            self.cols += [k for k in r if k not in self.cols]
            self.rangs.append((nom, r))
        elif q == "Tableaux":
            n = len(self.wb.sheetnames)
            convertir.en_xlsx(d, nom, self.suivi, True, self.wb, os.path.splitext(nom)[0][:14] + " ")
            if len(self.wb.sheetnames) == n:
                raise m.Refus("Aucun tableau trouvé.")
        else:
            r = u.informations(d)
            if not r:
                raise m.Refus("Aucune information trouvée.")
            self.rangs += [(nom, *x) for x in r]

    def apres_donnees(self):
        if self.rangs:
            if isinstance(self.rangs[0][1], dict):
                t = [["Fichier"] + self.cols] + [[n] + [r.get(k, "") for k in self.cols] for n, r in self.rangs]
            else:
                t = [["Fichier", "Genre", "Valeur", "Page"]] + [list(r) for r in self.rangs]
            feuille(self.wb, "Données", t)
        if self.wb.sheetnames:
            import io
            b = io.BytesIO()
            self.wb.save(b)
            self.ecrire(m.nom_libre(os.path.join(self.j["sortie"] or os.path.dirname(self.j["fichiers"][0]), "Données extraites.xlsx")), b.getvalue())

    def f_recus(self, f):
        d = self.lire(f, False).doc
        u.ocr(d, suivi=self.suivi)
        r = u.lire_recu("\n".join(p.get_text(sort=True) for p in d))
        self.res["lignes"].append(dict(r, fichier=f))

    def f_comparer(self, f):
        if self.i:
            return
        a, b = (self.lire(x, False).doc for x in self.j["fichiers"])
        self.n = 1
        r, n = u.comparer(a, b, *self.o["noms"], suivi=self.suivi)
        self.res["differences"] = n
        self.ecrire(os.path.join(self.j["sortie"], "comparaison.pdf"), r.tobytes(garbage=3, deflate=True))


def _texte_visible(doc):
    """Pour convertir un scan : un document avec le vrai texte lu, sans l'image pleine page qui le recouvrirait."""
    res = mu.open()
    for p in doc:
        inv = [s for s in p.get_texttrace() if s["type"] == 3]
        if not inv:
            res.insert_pdf(doc, from_page=p.number, to_page=p.number)
            continue
        q = res.new_page(width=p.rect.width, height=p.rect.height)
        for b in p.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                t = " ".join(s["text"].strip() for s in l["spans"] if s["text"].strip())
                if t:
                    r = m.vers_vue(p, l["bbox"])
                    f = u._police(t)
                    ref = f[0].text_length(t, 10)
                    u.poser(q, (r.x0, r.y1 - r.height * .22), t, max(5, min(40, round(min(r.height * .85, 10 * r.width / max(1, ref)) * 2) / 2)), police=f)
    return res


def feuille(wb, nom, rangs):
    from openpyxl.styles import Font, PatternFill
    f = wb.create_sheet(nom)
    for r in rangs:
        f.append(["'" + x if isinstance(x, str) and x[:1] == "=" else x for x in r])
    for c in f[1]:
        c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="EDF2FA")
    for col in f.columns:
        f.column_dimensions[col[0].column_letter].width = max(10, min(60, max(len(str(c.value or "")) for c in col) + 3))
    f.freeze_panes = "A2"
    return f


def principal(chemin):
    with open(chemin, encoding="utf-8") as f:
        job = json.load(f)
    secrets = json.loads(os.environ.pop("PDFVIP_SECRETS", "{}"))
    with open(job["suivi"], "a", encoding="utf-8") as s:
        def dire(**k):
            s.write(json.dumps(k, ensure_ascii=False) + "\n")
            s.flush()
        try:
            dire(fini=Moteur(job, secrets, dire).executer())
        except Exception as x:
            dire(echec=str(x), trace=traceback.format_exc())
    return 0

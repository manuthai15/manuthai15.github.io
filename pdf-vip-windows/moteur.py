"""Moteur PDF de PDF VIP : toutes les opérations sur les fichiers, sans interface."""
import contextlib
import hashlib
import os
import re
import sys
import tempfile
import warnings

import pymupdf as mu

warnings.filterwarnings("ignore", module="pymupdf")
mu.TOOLS.mupdf_display_errors(False)
mu.TOOLS.mupdf_display_warnings(False)
mu._layout_enabled = False       # détection classique des tableaux, sans le gros modèle en option

IMAGES = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff", ".webp")


SANS_LIGATURES = mu.TEXTFLAGS_TEXT & ~mu.TEXT_PRESERVE_LIGATURES      # « ﬁ » devient « fi »


class Refus(Exception):
    """Erreur à montrer telle quelle à l'utilisateur."""


class MotDePasse(Exception):
    pass


# ---------------------------------------------------------------- document
class Document:
    """PDF gardé en mémoire (le fichier n'est jamais verrouillé), avec annuler/rétablir."""

    MAX_ANNUL = 30
    MAX_OCTETS = 600_000_000

    def __init__(self, donnees=None, chemin=None, mot_de_passe=None):
        self.chemin = chemin
        self.modifie = False
        self.protection = None      # {"user","owner","perm"} appliqué à l'enregistrement
        self.lecture_seule = False
        self.annul, self.retabl = [], []
        if donnees is None:
            self.doc = mu.open()
            return
        self.doc = mu.open(stream=donnees, filetype="pdf")
        droits = 4
        verrou = bool(self.doc.needs_pass)      # à lire une seule fois : le relire après l'ouverture reverrouille le contenu
        if verrou:
            if mot_de_passe is None:
                raise MotDePasse()
            droits = self.doc.authenticate(mot_de_passe)
            if not droits:
                raise MotDePasse()
        chiffre = bool((self.doc.metadata or {}).get("encryption"))
        if chiffre:
            if mot_de_passe:
                droits = max(droits, self.doc.authenticate(mot_de_passe))
            perm = self.doc.permissions
            modifiable = bool(perm & mu.PDF_PERM_MODIFY)
            proprio = droits in (4, 6) and mot_de_passe is not None
            self.lecture_seule = not modifiable and not proprio
            pw = mot_de_passe or ""
            self.protection = {"user": pw if verrou or droits in (2, 6) else "",
                               "owner": pw, "perm": perm}
            if self.lecture_seule:
                self._original = donnees
        if self.doc.page_count == 0:
            raise Refus("Ce PDF ne contient aucune page.")

    @classmethod
    def ouvrir(cls, chemin, mot_de_passe=None):
        with open(chemin, "rb") as f:
            donnees = f.read()
        ext = os.path.splitext(chemin)[1].lower()
        if ext in IMAGES:
            d = cls(image_en_pdf(donnees, ext))
            d.chemin, d.modifie = None, True
            return d
        try:
            return cls(donnees, chemin, mot_de_passe)
        except (MotDePasse, Refus):
            raise
        except Exception:
            raise Refus("Ce fichier n'est pas un PDF lisible, ou il est abîmé.")

    # -- annuler / rétablir
    def _photo(self):
        return self.doc.tobytes(garbage=0, encryption=mu.PDF_ENCRYPT_NONE)

    def avant_modif(self):
        if self.lecture_seule:
            raise Refus("Ce PDF est protégé contre la modification.\n"
                        "Va dans Protéger > Retirer la protection et donne le mot de passe propriétaire.")
        self.annul.append((self._photo(), self.modifie, self.protection))
        self.retabl.clear()
        while len(self.annul) > self.MAX_ANNUL or (
                len(self.annul) > 1 and sum(len(a[0]) for a in self.annul) > self.MAX_OCTETS):
            self.annul.pop(0)

    def _restaurer(self, src, dst):
        if not src:
            return False
        dst.append((self._photo(), self.modifie, self.protection))
        data, _, self.protection = src.pop()
        self.doc = mu.open(stream=data, filetype="pdf")
        self.modifie = True
        return True

    def annuler(self):
        return self._restaurer(self.annul, self.retabl)

    def retablir(self):
        return self._restaurer(self.retabl, self.annul)

    def modifier(self, fonction, *a, **k):
        """Exécute une modification ; en cas d'échec, le document revient à son état d'avant."""
        self.avant_modif()
        try:
            r = fonction(self.doc, *a, **k)
        except Exception:
            data, modif, prot = self.annul.pop()
            self.doc = mu.open(stream=data, filetype="pdf")
            self.modifie, self.protection = modif, prot
            raise
        self.modifie = True
        return r

    # -- enregistrer
    def octets(self, **options):
        o = dict(garbage=3, deflate=True)
        o.update(options)
        if self.lecture_seule:
            return self._original
        p = self.protection
        if p and (p["user"] or p["owner"]):
            o.update(encryption=mu.PDF_ENCRYPT_AES_256, user_pw=p["user"], owner_pw=p["owner"] or p["user"],
                     permissions=p["perm"])
        else:
            o["encryption"] = mu.PDF_ENCRYPT_NONE
        return self.doc.tobytes(**o)

    def enregistrer(self, chemin):
        ecrire(chemin, self.octets())
        self.chemin, self.modifie = chemin, False

    @property
    def signe_numeriquement(self):
        try:
            return self.doc.get_sigflags() == 3
        except Exception:
            return False


def ecrire(chemin, donnees):
    """Écrit d'abord à côté puis remplace : une coupure n'abîme jamais l'original."""
    dossier = os.path.dirname(os.path.abspath(chemin))
    fd, tmp = tempfile.mkstemp(suffix=".tmp", dir=dossier)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(donnees)
        os.replace(tmp, chemin)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def image_en_pdf(donnees, ext=".png"):
    with mu.open(stream=donnees, filetype=ext.lstrip(".")) as im:
        return im.convert_to_pdf()


# Toutes les positions échangées avec l'interface sont « telles qu'on les voit ».
# Sur une page tournée, le PDF en stocke d'autres : ces deux fonctions font la conversion.
def vers_pdf(page, g):
    return (mu.Rect(g) if len(g) == 4 else mu.Point(g)) * page.derotation_matrix


def vers_vue(page, g):
    return (mu.Rect(g) if len(g) == 4 else mu.Point(g)) * page.rotation_matrix


@contextlib.contextmanager
def sans_rotation(page):
    """Certaines écritures de MuPDF se trompent d'endroit sur une page tournée ET recadrée."""
    rot = page.rotation
    if rot:
        page.set_rotation(0)
    try:
        yield rot
    finally:
        if rot:
            page.set_rotation(rot)


def _vecteur(v, m):
    return mu.Point(v[0] * m.a + v[1] * m.c, v[0] * m.b + v[1] * m.d)


# ---------------------------------------------------------------- polices
_POLICES_WIN = {
    "arial": ("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf"),
    "calibri": ("calibri.ttf", "calibrib.ttf", "calibrii.ttf", "calibriz.ttf"),
    "timesnewroman": ("times.ttf", "timesbd.ttf", "timesi.ttf", "timesbi.ttf"),
    "verdana": ("verdana.ttf", "verdanab.ttf", "verdanai.ttf", "verdanaz.ttf"),
    "tahoma": ("tahoma.ttf", "tahomabd.ttf", "tahoma.ttf", "tahomabd.ttf"),
    "georgia": ("georgia.ttf", "georgiab.ttf", "georgiai.ttf", "georgiaz.ttf"),
    "segoeui": ("segoeui.ttf", "segoeuib.ttf", "segoeuii.ttf", "segoeuiz.ttf"),
    "couriernew": ("cour.ttf", "courbd.ttf", "couri.ttf", "courbi.ttf"),
    "trebuchet": ("trebuc.ttf", "trebucbd.ttf", "trebucit.ttf", "trebucbi.ttf"),
    "comicsans": ("comic.ttf", "comicbd.ttf", "comici.ttf", "comicz.ttf"),
}
_BASE = {"sans": ("helv", "hebo", "heit", "hebi"), "serif": ("tiro", "tibo", "tiit", "tibi"),
         "mono": ("cour", "cobo", "coit", "cobi")}
FAMILLES = {"Sans empattement (Arial)": "sans", "Avec empattement (Times)": "serif", "Machine à écrire (Courier)": "mono"}


def _couvre(police, texte):
    return all(c.isspace() or police.has_glyph(ord(c)) for c in texte)


def choisir_police(texte, famille="sans", gras=False, italique=False, nom="", doc=None, page=None):
    """La police d'origine si elle contient toutes les lettres, sinon la plus proche."""
    propre = re.sub(r"^[A-Z]{6}\+", "", nom or "")
    if doc is not None and page is not None and propre:
        for f in page.get_fonts(full=True):
            if re.sub(r"^[A-Z]{6}\+", "", f[3]) == propre:
                try:
                    data = doc.extract_font(f[0])[3]
                    if data:
                        p = mu.Font(fontbuffer=data)
                        if _couvre(p, texte):
                            return p
                except Exception:
                    pass
    i = (1 if gras else 0) + (2 if italique else 0)
    cle = re.sub(r"[^a-z]", "", propre.lower())
    dossier = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    if sys.platform == "win32" and cle:
        for k, fichiers in _POLICES_WIN.items():
            if cle.startswith(k):
                chemin = os.path.join(dossier, fichiers[i])
                if os.path.exists(chemin):
                    p = mu.Font(fontfile=chemin)
                    if _couvre(p, texte):
                        return p
    p = mu.Font(_BASE[famille][i])
    if not _couvre(p, texte):
        secours = mu.Font("cjk")
        if _couvre(secours, texte):
            return secours
        if sys.platform == "win32":
            for fichier in ("segoeui.ttf", "LeelawUI.ttf", "tahoma.ttf"):
                chemin = os.path.join(dossier, fichier)
                if os.path.exists(chemin):
                    q = mu.Font(fontfile=chemin)
                    if _couvre(q, texte):
                        return q
        raise Refus("Aucune police disponible ne contient toutes ces lettres.")
    return p


def rgb(entier):
    return tuple(((entier >> d) & 255) / 255 for d in (16, 8, 0))


# ---------------------------------------------------------------- texte
def _famille(nom, drapeaux):
    """Le nom de la police d'abord : l'indication du PDF est souvent fausse."""
    if re.search(r"cour|mono|consol|typewriter", nom):
        return "mono"
    if re.search(r"sans|arial|helv|calibri|verdana|tahoma|segoe|roboto|lato|trebuc|gothic|heiti|aptos|inter", nom):
        return "sans"
    if re.search(r"times|serif|roman|georgia|garamond|cambria|palat|book|minion|cmr", nom):
        return "serif"
    return "mono" if drapeaux & 8 else "serif" if drapeaux & 4 else "sans"


def lignes_de_texte(page):
    """Lignes modifiables d'une page. « vue » : rectangle affiché ; le reste est en coordonnées du PDF."""
    res = []
    for b in page.get_text("dict", flags=mu.TEXT_PRESERVE_WHITESPACE)["blocks"]:
        for l in b.get("lines", []):
            spans = [s for s in l["spans"] if s["text"]]
            texte = "".join(s["text"] for s in spans)
            if not texte.strip():
                continue
            s = max(spans, key=lambda s: len(s["text"].strip()))
            nom = s["font"].lower()
            fl = s["flags"]
            res.append(dict(
                rect=mu.Rect(l["bbox"]), vue=vers_vue(page, l["bbox"]), texte=texte, origine=mu.Point(spans[0]["origin"]), dir=tuple(l["dir"]),
                taille=s["size"], couleur=rgb(s["color"]), police=s["font"],
                gras=bool(fl & 16) or "bold" in nom, italique=bool(fl & 2) or "italic" in nom or "oblique" in nom,
                famille=_famille(nom, fl),
                mixte=len({(x["font"], round(x["size"], 1), x["color"]) for x in spans if x["text"].strip()}) > 1))
    return res


def ecrire_ligne(doc, page, origine, texte, taille, couleur=(0, 0, 0), famille="sans", gras=False,
                 italique=False, nom="", dir=(1, 0)):
    police = choisir_police(texte, famille, gras, italique, nom, doc, page)
    origine = mu.Point(origine)
    tampon = police.buffer
    nom_pdf = "VIP" + hashlib.md5(tampon).hexdigest()[:10]
    page.insert_font(fontname=nom_pdf, fontbuffer=tampon)
    morph = None
    if abs(dir[0] - 1) > 1e-3 or abs(dir[1]) > 1e-3:
        morph = (origine, mu.Matrix(dir[0], -dir[1], dir[1], dir[0], 0, 0))
    # insert_text et non TextWriter, qui décale le texte sur les pages recadrées
    page.insert_text(origine, texte, fontname=nom_pdf, fontsize=taille, color=couleur, morph=morph)


def _effacer_texte(page, rect, dir=(1, 0)):
    """Retire le texte d'une ligne sans toucher aux lignes voisines, aux images ni aux traits."""
    r = mu.Rect(rect)
    if abs(dir[0]) > 0.99:
        h = r.height * 0.3
        r = mu.Rect(r.x0, r.y0 + h, r.x1, r.y1 - h)
    elif abs(dir[1]) > 0.99:
        w = r.width * 0.3
        r = mu.Rect(r.x0 + w, r.y0, r.x1 - w, r.y1)
    with sans_rotation(page):
        page.add_redact_annot(r, fill=False, cross_out=False)
        page.apply_redactions(images=mu.PDF_REDACT_IMAGE_NONE, graphics=mu.PDF_REDACT_LINE_ART_NONE)


def remplacer_ligne(doc, n, ligne, texte, taille=None, couleur=None, gras=None, italique=None, famille=None,
                    decalage=(0, 0)):
    page = doc[n]
    g = ligne["gras"] if gras is None else gras
    i = ligne["italique"] if italique is None else italique
    fam = famille or ligne["famille"]
    meme = g == ligne["gras"] and i == ligne["italique"] and fam == ligne["famille"]
    texte = texte.rstrip("\n")
    if texte.strip():       # vérifie que la police existe avant d'effacer
        choisir_police(texte, fam, g, i, ligne["police"] if meme else "", doc, page)
        ecr = dict(taille=taille or ligne["taille"], couleur=couleur or ligne["couleur"], famille=fam, gras=g,
                   italique=i, nom=ligne["police"] if meme else "", dir=ligne["dir"])
    _effacer_texte(page, ligne["rect"], ligne["dir"])
    if texte.strip():
        page = doc[n]
        ecrire_ligne(doc, page, ligne["origine"] + _vecteur(decalage, page.derotation_matrix), texte, **ecr)


def ajouter_texte(doc, n, point, texte, taille=12, couleur=(0, 0, 0), famille="sans", gras=False, italique=False):
    """point = coin haut gauche."""
    page = doc[n]
    y = point[1] + taille * 0.95
    for l in texte.split("\n"):
        if l.strip():
            ecrire_ligne(doc, page, vers_pdf(page, (point[0], y)), l, taille, couleur, famille, gras, italique,
                         dir=tuple(_vecteur((1, 0), page.derotation_matrix)))
        y += taille * 1.25


# ---------------------------------------------------------------- images et formes
def images_de_page(page):
    res = []
    for im in page.get_image_info(xrefs=True):
        if im["xref"]:
            res.append((vers_vue(page, im["bbox"]), im["xref"]))
    return res


def placer_image(doc, n, rect, donnees):
    page = doc[n]
    r = vers_pdf(page, rect)
    with sans_rotation(page) as rot:
        page.insert_image(r, stream=donnees, keep_proportion=True, rotate=rot)


def supprimer_image(doc, n, rect):
    page = doc[n]
    r = vers_pdf(page, rect)
    with sans_rotation(page):
        page.add_redact_annot(r + (1, 1, -1, -1), fill=False, cross_out=False)
        page.apply_redactions(images=mu.PDF_REDACT_IMAGE_REMOVE, graphics=mu.PDF_REDACT_LINE_ART_NONE,
                              text=mu.PDF_REDACT_TEXT_NONE)


def remplacer_image(doc, n, rect, donnees):
    supprimer_image(doc, n, rect)
    placer_image(doc, n, rect, donnees)


def caviarder(doc, n, rects):
    """Supprime vraiment le contenu sous la zone (texte, pixels d'image, traits) puis noircit."""
    page = doc[n]
    rects = [vers_pdf(page, r) for r in rects]
    for a in list(page.annots() or []):
        if any(a.rect.intersects(mu.Rect(r)) for r in rects):
            page.delete_annot(a)
    for w in list(page.widgets() or []):
        if any(w.rect.intersects(mu.Rect(r)) for r in rects):
            page.delete_widget(w)
    with sans_rotation(page):
        for r in rects:
            page.add_redact_annot(mu.Rect(r), fill=(0, 0, 0), cross_out=False)
        page.apply_redactions(images=mu.PDF_REDACT_IMAGE_PIXELS, graphics=mu.PDF_REDACT_LINE_ART_REMOVE_IF_TOUCHED)


# ---------------------------------------------------------------- pages
def tourner(doc, pages, angle):
    for n in pages:
        doc[n].set_rotation((doc[n].rotation + angle) % 360)


def supprimer_pages(doc, pages):
    if len(set(pages)) >= doc.page_count:
        raise Refus("Un PDF doit garder au moins une page.")
    doc.delete_pages(sorted(set(pages)))


def deplacer_pages(doc, pages, cible):
    """Déplace les pages choisies pour qu'elles arrivent avant la page « cible » (0..nb)."""
    pages = sorted(set(pages))
    reste_avant = [i for i in range(cible) if i not in pages]
    reste_apres = [i for i in range(cible, doc.page_count) if i not in pages]
    doc.select(reste_avant + pages + reste_apres)
    return len(reste_avant)


def page_vierge(doc, position, modele=None):
    r = doc[modele].rect if modele is not None and doc.page_count else mu.paper_rect("a4")
    doc.new_page(position, width=r.width, height=r.height)


def dupliquer(doc, pages):
    for n in sorted(set(pages), reverse=True):
        doc.fullcopy_page(n, n + 1 if n + 1 < doc.page_count else -1)


def inserer(doc, position, autre):
    doc.insert_pdf(autre, start_at=position if position < doc.page_count else -1)


def extraire(doc, pages):
    nouveau = mu.open()
    for n in pages:
        nouveau.insert_pdf(doc, from_page=n, to_page=n)
    return nouveau


def recadrer(doc, pages, marges):
    """marges = (gauche, haut, droite, bas) à retirer, en points, telles qu'on les voit."""
    for n in pages:
        page = doc[n]
        g, h, d, b = marges
        r = page.rect
        voulu = mu.Rect(g, h, r.width - d, r.height - b)
        if voulu.width < 20 or voulu.height < 20:
            raise Refus(f"La page {n + 1} serait trop petite après ce recadrage.")
        voulu = vers_pdf(page, voulu)
        cb = page.cropbox
        page.set_cropbox(mu.Rect(cb.x0 + voulu.x0, cb.y0 + voulu.y0, cb.x0 + voulu.x1, cb.y0 + voulu.y1))


def annuler_recadrage(doc, pages):
    for n in pages:
        page = doc[n]
        page.set_cropbox(page.mediabox)


def analyser_plages(texte, total):
    """« 1-3, 5, 8- » -> [[0,1,2],[4],[7..]]"""
    groupes = []
    for bout in re.split(r"[,;]", texte):
        bout = bout.strip()
        if not bout:
            continue
        m = re.fullmatch(r"(\d*)\s*(-?)\s*(\d*)", bout)
        if not m or not (m[1] or m[3]):
            raise Refus(f"Je ne comprends pas « {bout} ». Exemple : 1-3, 5, 8-10")
        a = int(m[1] or 1)
        b = int(m[3]) if m[3] else (total if m[2] else a)
        if a < 1 or b > total or a > b:
            raise Refus(f"« {bout} » sort du document, qui a {total} page(s).")
        groupes.append(list(range(a - 1, b)))
    if not groupes:
        raise Refus("Indique au moins une page.")
    return groupes


def nom_libre(chemin):
    base, ext = os.path.splitext(chemin)
    i = 2
    while os.path.exists(chemin):
        chemin = f"{base} ({i}){ext}"
        i += 1
    return chemin


def diviser(doc, groupes, dossier, base):
    sorties = []
    for i, g in enumerate(groupes, 1):
        pages = f"page {g[0] + 1}" if len(g) == 1 else f"pages {g[0] + 1}-{g[-1] + 1}"
        n = extraire(doc, g)
        c = nom_libre(os.path.join(dossier, f"{base} - {pages}.pdf"))
        ecrire(c, n.tobytes(garbage=3, deflate=True))
        sorties.append(c)
    return sorties


def fusionner(sources):
    """sources : liste d'objets pymupdf déjà ouverts et déverrouillés."""
    res = mu.open()
    for s in sources:
        decal = res.page_count
        res.insert_pdf(s)
        toc = s.get_toc()
        if toc:
            res.set_toc(res.get_toc() + [[l, t, p + decal if p > 0 else p] for l, t, p in toc])
    return res


# ---------------------------------------------------------------- compression
NIVEAUX = {"Légère (qualité d'impression)": (220, 85), "Moyenne (conseillée)": (150, 70), "Forte (pour envoyer par mail)": (96, 50)}


def compresser(document, niveau):
    dpi, qualite = NIVEAUX[niveau]
    copie = mu.open(stream=document._photo(), filetype="pdf")
    copie.rewrite_images(dpi_threshold=dpi + 10, dpi_target=dpi, quality=qualite)
    try:
        copie.subset_fonts()
    except Exception:
        pass
    d = Document()
    d.protection = document.protection
    resultats = []
    for x in (copie, document.doc):     # si réduire les images n'apporte rien, on garde les originales
        d.doc = x
        resultats.append(d.octets(garbage=4, deflate=True, deflate_images=True, deflate_fonts=True, use_objstms=1))
    return min(resultats, key=len)


# ---------------------------------------------------------------- commentaires
def mots_entre(page, a, b):
    """Rectangles (un par ligne) et texte entre deux points, comme une sélection de texte."""
    mots = page.get_text("words", flags=mu.TEXTFLAGS_WORDS & ~mu.TEXT_PRESERVE_LIGATURES, sort=False)
    a, b = vers_pdf(page, a), vers_pdf(page, b)
    if not mots:
        return [], ""

    def proche(p):
        def dist(m):
            dy = max(m[1] - p[1], 0, p[1] - m[3])
            dx = max(m[0] - p[0], 0, p[0] - m[2])
            return dy * 4 + dx
        return min(range(len(mots)), key=lambda i: dist(mots[i]))
    i, j = sorted((proche(a), proche(b)))
    lignes, texte = {}, {}
    for m in mots[i:j + 1]:
        k = (m[5], m[6])
        lignes[k] = lignes[k] | mu.Rect(m[:4]) if k in lignes else mu.Rect(m[:4])
        texte.setdefault(k, []).append(m[4])
    return [vers_vue(page, r) for r in lignes.values()], "\n".join(" ".join(t) for t in texte.values())


def annoter(doc, n, genre, geo, couleur=(1, 0.8, 0), epaisseur=2, texte="", auteur="", opacite=1.0, taille=12):
    page = doc[n]
    if genre in ("surligner", "souligner", "barrer"):
        f = {"surligner": page.add_highlight_annot, "souligner": page.add_underline_annot,
             "barrer": page.add_strikeout_annot}[genre]
        a = f([vers_pdf(page, r).quad for r in geo])
        a.set_colors(stroke=couleur)
    elif genre == "note":
        a = page.add_text_annot(vers_pdf(page, geo), texte, icon="Comment")
        a.set_colors(stroke=couleur)
    elif genre == "encre":
        a = page.add_ink_annot([[tuple(vers_pdf(page, p)) for p in trait] for trait in geo])
        a.set_colors(stroke=couleur)
        a.set_border(width=epaisseur)
    elif genre in ("rectangle", "ellipse"):
        a = (page.add_rect_annot if genre == "rectangle" else page.add_circle_annot)(vers_pdf(page, geo))
        a.set_colors(stroke=couleur)
        a.set_border(width=epaisseur)
    elif genre in ("trait", "fleche"):
        a = page.add_line_annot(vers_pdf(page, geo[0]), vers_pdf(page, geo[1]))
        a.set_colors(stroke=couleur)
        a.set_border(width=epaisseur)
        if genre == "fleche":
            a.set_line_ends(mu.PDF_ANNOT_LE_NONE, mu.PDF_ANNOT_LE_CLOSED_ARROW)
    elif genre == "zone":
        a = page.add_freetext_annot(vers_pdf(page, geo), texte, rotate=page.rotation, fontsize=taille, fontname="helv", text_color=couleur,
                                    fill_color=(1, 1, 0.88))
    else:
        raise ValueError(genre)
    if genre != "zone":
        a.set_opacity(opacite)
    a.set_info(content=texte, title=auteur)
    a.update()
    return a.xref


NOMS_ANNOT = {"Highlight": "Surlignage", "Underline": "Soulignement", "StrikeOut": "Texte barré", "Text": "Note",
              "Ink": "Dessin", "Square": "Rectangle", "Circle": "Ellipse", "Line": "Trait", "FreeText": "Zone de texte",
              "Stamp": "Tampon", "Squiggly": "Soulignement ondulé", "Polygon": "Polygone", "PolyLine": "Ligne brisée",
              "Caret": "Insertion", "FileAttachment": "Pièce jointe", "Redact": "Zone à caviarder"}


def commentaires(doc):
    res = []
    for n in range(doc.page_count):
        for a in doc[n].annots() or []:
            if a.type[1] in ("Popup", "Link", "Widget"):
                continue
            res.append(dict(page=n, xref=a.xref, genre="Flèche" if a.type[1] == "Line" and any(a.line_ends or ()) else NOMS_ANNOT.get(a.type[1], a.type[1]),
                            texte=a.info.get("content", ""), auteur=a.info.get("title", ""), rect=vers_vue(doc[n], a.rect)))
    return res


def modifier_annot(doc, n, xref, texte=None, supprimer=False):
    page = doc[n]
    a = page.load_annot(xref)
    if supprimer:
        page.delete_annot(a)
    else:
        a.set_info(content=texte)
        a.update()


# ---------------------------------------------------------------- formulaires
def champs(page):
    return [dict(rect=vers_vue(page, w.rect), xref=w.xref, genre=w.field_type, nom=w.field_name, valeur=w.field_value,
                 choix=w.choice_values or [], multi=bool(w.field_flags & mu.PDF_TX_FIELD_IS_MULTILINE)
                 if w.field_type == mu.PDF_WIDGET_TYPE_TEXT else False,
                 bloque=bool(w.field_flags & mu.PDF_FIELD_IS_READ_ONLY)) for w in page.widgets() or []]


def remplir(doc, n, xref, valeur):
    page = doc[n]
    for w in page.widgets():
        if w.xref == xref:
            w.field_value = valeur
            w.update()
            return
    raise Refus("Ce champ n'existe plus.")


def aplatir(doc):
    doc.bake()


# ---------------------------------------------------------------- divers
def texte_complet(doc):
    return "\n\n".join(p.get_text(flags=SANS_LIGATURES, sort=True).strip() for p in doc).strip()


def chercher(doc, mot):
    return [(n, vers_vue(doc[n], r)) for n in range(doc.page_count) for r in doc[n].search_for(mot)]


def nettoyer_infos(doc):
    """Retire auteur, dates, logiciel, pièces jointes cachées et scripts."""
    doc.scrub(attached_files=True, clean_pages=False, embedded_files=True, hidden_text=False, javascript=True,
              metadata=True, redactions=False, remove_links=False, reset_fields=False, reset_responses=False,
              thumbnails=True, xml_metadata=True)

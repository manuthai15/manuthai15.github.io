"""Outils ajoutés en version 2 : en-têtes, filigranes, OCR, pages vierges, champs, comparaison, données, reçus."""
import difflib
import math
import os
import re
import sys
from datetime import date

import pymupdf as mu

import moteur as m

POSITIONS = ["En haut à gauche", "En haut au centre", "En haut à droite", "En bas à gauche", "En bas au centre", "En bas à droite"]
LANGUES = {"Français et anglais": "fra+eng", "Français": "fra", "Anglais": "eng", "Thaï et anglais": "tha+eng", "Espagnol": "spa",
           "Italien": "ita", "Allemand": "deu"}
MM = 72 / 25.4


def ressource(*p):
    return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), *p)


# ---------------------------------------------------------------- textes posés sur les pages
def _police(texte):
    """Police standard, non incorporée quand c'est possible : le fichier ne grossit pas."""
    try:
        texte.encode("latin-1")
        return mu.Font("helv"), None
    except UnicodeEncodeError:
        p = m.choisir_police(texte)
        return p, p.buffer


def poser(page, point, texte, taille, couleur=(0, 0, 0), angle=0, opacite=1.0, dessus=True, police=None):
    """Écrit à un endroit « tel qu'on le voit ». angle en degrés, vers le haut."""
    _, tampon = police or _police(texte)
    nom = "helv"
    if tampon:
        nom = "VIP" + m.hashlib.md5(tampon).hexdigest()[:10]
        page.insert_font(fontname=nom, fontbuffer=tampon)
    o = m.vers_pdf(page, point)
    a = math.radians(angle)
    d = m._vecteur((math.cos(a), -math.sin(a)), page.derotation_matrix)
    morph = None if abs(d.x - 1) < 1e-6 else (o, mu.Matrix(d.x, -d.y, d.y, d.x, 0, 0))
    page.insert_text(o, texte, fontname=nom, fontsize=taille, color=couleur, morph=morph, fill_opacity=opacite, stroke_opacity=opacite,
                     overlay=dessus)


def _placer(page, position, largeur, taille, marge):
    i = POSITIONS.index(position)
    r = page.rect
    x = [marge, (r.width - largeur) / 2, r.width - marge - largeur][i % 3]
    y = marge + taille * .75 if i < 3 else r.height - marge
    return x, y


def _variables(t, n, total, nom, debut=1):
    return (t.replace("{page}", str(n + debut)).replace("{total}", str(total + debut - 1)).replace("{date}", date.today().strftime("%d/%m/%Y"))
            .replace("{nom}", nom))


def entete(doc, o, nom=""):
    marge = o.get("marge", 10) * MM
    total = doc.page_count
    for page in doc:
        if page.number < o.get("sauter", 0):
            continue
        for pos in POSITIONS:
            t = _variables(o.get(pos, "") or "", page.number, total, nom, o.get("debut", 1))
            if t:
                f = _police(t)
                poser(page, _placer(page, pos, f[0].text_length(t, o["taille"]), o["taille"], marge), t, o["taille"], o["couleur"], police=f)


def bates(doc, o, premier=None):
    """Numérotation Bates. Renvoie le prochain numéro, pour continuer sur le fichier suivant."""
    n = o["debut"] if premier is None else premier
    for page in doc:
        t = f"{o['prefixe']}{n:0{o['chiffres']}d}{o['suffixe']}"
        f = _police(t)
        poser(page, _placer(page, o["position"], f[0].text_length(t, o["taille"]), o["taille"], 8 * MM), t, o["taille"], o["couleur"], police=f)
        n += 1
    return n


def filigrane(doc, o):
    op = o["opacite"] / 100
    if o.get("image"):
        data = _image_transparente(o["image"], op)
        for page in doc:
            r = page.rect
            w = r.width * .6
            q = mu.Rect((r.width - w) / 2, (r.height - w) / 2, (r.width + w) / 2, (r.height + w) / 2)
            m.placer_image(doc, page.number, q, data)
        return
    t = o["texte"].strip()
    if not t:
        raise m.Refus("Écris le texte du filigrane, ou choisis une image.")
    f = _police(t)
    a = math.radians(o["angle"])
    for page in doc:
        r = page.rect
        taille = o["taille"]
        L = f[0].text_length(t, taille)
        dispo = min(r.width / max(abs(math.cos(a)), .05), r.height / max(abs(math.sin(a)), .05)) * .92
        if L > dispo:
            taille, L = taille * dispo / L, dispo
        h = taille * .35
        x = r.width / 2 - math.cos(a) * L / 2 + math.sin(a) * h
        y = r.height / 2 + math.sin(a) * L / 2 + math.cos(a) * h
        poser(page, (x, y), t, taille, o["couleur"], o["angle"], op, police=f)


def _image_transparente(chemin, op):
    px = mu.Pixmap(chemin)
    if px.colorspace is None or px.colorspace.n != 3:
        px = mu.Pixmap(mu.csRGB, px)
    if not px.alpha:
        px = mu.Pixmap(px, 1)
    al = bytes(px.samples)[3::4]
    px.set_alpha(bytes(int(x * op) for x in al))
    return px.tobytes("png")


def fond(doc, o):
    for page in doc:
        r = m.vers_pdf(page, (0, 0, page.rect.width, page.rect.height))
        if o.get("image"):
            with m.sans_rotation(page) as rot:
                page.insert_image(r, filename=o["image"], keep_proportion=False, overlay=False, rotate=rot)
        else:
            page.draw_rect(r, color=None, fill=o["couleur"], overlay=False, width=0)


def signer_image(doc, o):
    with open(o["image"], "rb") as f:
        data = f.read()
    px = mu.Pixmap(data)
    w = o["largeur"] * MM
    h = w * px.height / px.width
    pages = {"Dernière page": [doc.page_count - 1], "Première page": [0], "Toutes les pages": range(doc.page_count)}[o["pages"]]
    for n in pages:
        r = doc[n].rect
        i, mg = POSITIONS.index(o["position"]), 15 * MM
        x = [mg, (r.width - w) / 2, r.width - mg - w][i % 3]
        y = mg if i < 3 else r.height - mg - h
        m.placer_image(doc, n, (x, y, x + w, y + h), data)


# ---------------------------------------------------------------- pages vierges
def est_vierge(page):
    if page.get_text().strip() or next(iter(page.widgets() or []), None) or next(iter(page.annots() or []), None):
        return False
    px = page.get_pixmap(dpi=60, colorspace=mu.csGRAY, alpha=False)
    d = bytes(px.samples)
    clair = max(d.count(v) and v for v in range(256))
    sombres = sum(d.count(v) for v in range(0, max(1, clair - 45)))
    return sombres < len(d) * .0004


def pages_vierges(doc):
    return [p.number for p in doc if est_vierge(p)]


def supprimer_vierges(doc, o=None):
    v = pages_vierges(doc)
    if len(v) >= doc.page_count:
        raise m.Refus("Toutes les pages sont vierges.")
    if v:
        doc.delete_pages(v)
    return len(v)


# ---------------------------------------------------------------- OCR
def tessdata():
    for d in (ressource("tessdata"), "/usr/share/tesseract-ocr/5/tessdata"):
        if os.path.isdir(d):
            return d
    raise m.Refus("Les fichiers de reconnaissance de texte sont absents. Réinstalle le logiciel.")


def a_besoin_ocr(page):
    return len(page.get_text().strip()) < 15 and bool(page.get_image_info() or page.get_drawings())


def ocr(doc, langue="fra+eng", tout=False, suivi=lambda i, n: None):
    """Ajoute un texte invisible par-dessus l'image : la page garde exactement son aspect. Renvoie le nombre de pages lues."""
    td, faites = tessdata(), 0
    for n in range(doc.page_count):
        suivi(n, doc.page_count)
        page = doc[n]
        if not (tout or a_besoin_ocr(page)):
            continue
        if tout and page.get_text().strip():        # l'ancien texte ferait doublon
            _retirer_texte_invisible(page)
        r = page.rect
        dpi = max(72, min(300, 72 * 5000 / max(r.width, r.height)))
        px = page.get_pixmap(dpi=int(dpi), alpha=False, annots=False)
        with mu.open(stream=px.pdfocr_tobytes(compress=True, language=langue, tessdata=td), filetype="pdf") as src:
            for im in src[0].get_images():
                src[0].delete_image(im[0])
            src = mu.open(stream=src.tobytes(garbage=3), filetype="pdf")
            q = m.vers_pdf(page, (0, 0, r.width, r.height))
            with m.sans_rotation(page) as rot:
                page.show_pdf_page(q, src, 0, rotate=rot, keep_proportion=False)
        faites += 1
    return faites


def _retirer_texte_invisible(page):
    rs = [mu.Rect(s["bbox"]) for s in page.get_texttrace() if s["type"] == 3]
    if rs:
        with m.sans_rotation(page):
            for r in rs:
                page.add_redact_annot(r, fill=False, cross_out=False)
            page.apply_redactions(images=mu.PDF_REDACT_IMAGE_NONE, graphics=mu.PDF_REDACT_LINE_ART_NONE)


# ---------------------------------------------------------------- création de formulaires
def ajouter_champ(doc, n, genre, rect, nom, choix=()):
    page = doc[n]
    pris = {w.field_name for p in doc for w in p.widgets() or []}
    base, i = nom, 2
    while nom in pris:
        nom, i = f"{base} {i}", i + 1
    w = mu.Widget()
    w.field_name = w.field_label = nom
    w.field_type = {"case": mu.PDF_WIDGET_TYPE_CHECKBOX, "liste": mu.PDF_WIDGET_TYPE_COMBOBOX}.get(genre, mu.PDF_WIDGET_TYPE_TEXT)
    w.rect = m.vers_pdf(page, rect)
    w.border_color, w.fill_color, w.border_width = (.55, .62, .74), (.95, .97, 1), .8
    w.text_font, w.text_fontsize = "Helv", 0 if genre == "case" else 11 if genre == "multi" else max(6, min(12, round(mu.Rect(rect).height * .62)))
    if genre == "multi":
        w.field_flags = mu.PDF_TX_FIELD_IS_MULTILINE
    if genre == "liste":
        w.choice_values = list(choix)
        w.field_value = choix[0]
    if page.rotation:
        w.rotate = page.rotation if hasattr(w, "rotate") else 0
    page.add_widget(w)
    return nom


def supprimer_champ(doc, n, xref):
    page = doc[n]
    for w in page.widgets():
        if w.xref == xref:
            page.delete_widget(w)
            return
    raise m.Refus("Ce champ n'existe plus.")


def renommer_champ(doc, n, xref, nom):
    for w in doc[n].widgets():
        if w.xref == xref:
            w.field_name = w.field_label = nom
            w.update()
            return


def zone_signature(doc, n, rect, qui):
    page = doc[n]
    r = mu.Rect(rect)
    page.draw_rect(m.vers_pdf(page, r), color=(.12, .31, .62), width=1, dashes="[4 3]")
    poser(page, (r.x0 + 5, r.y0 + 11), f"Signature de {qui}" if qui else "Signature", 9, (.12, .31, .62))
    poser(page, (r.x0 + 5, r.y1 - 6), "Date :", 8, (.35, .4, .5))


# ---------------------------------------------------------------- comparaison
def comparer(a, b, nom_a, nom_b, suivi=lambda i, n: None):
    """Rapport : les deux versions côte à côte, retiré en rouge, ajouté en vert."""
    def mots(d):
        return [(w[4], n, m.vers_vue(d[n], w[:4])) for n in range(d.page_count) for w in d[n].get_text("words", sort=True)]
    ma, mb = mots(a), mots(b)
    rouge, vert, resume = {}, {}, []
    suivi(0, 3)
    ops = difflib.SequenceMatcher(None, [x[0] for x in ma], [x[0] for x in mb], autojunk=False).get_opcodes() if len(ma) * len(mb) < 4e8 \
        else difflib.SequenceMatcher(None, [x[0] for x in ma], [x[0] for x in mb]).get_opcodes()
    for op, i, j, k, l in ops:
        if op == "equal":
            continue
        for x in ma[i:j]:
            rouge.setdefault(x[1], []).append(x[2])
        for x in mb[k:l]:
            vert.setdefault(x[1], []).append(x[2])
        p = (mb[k][1] if k < len(mb) and l > k else ma[i][1] if j > i else 0) + 1
        resume.append((p, " ".join(x[0] for x in ma[i:j]), " ".join(x[0] for x in mb[k:l])))
    suivi(1, 3)
    visuel = []
    for n in range(min(a.page_count, b.page_count)):      # différences d'image quand il n'y a pas de texte
        if not a[n].get_text().strip() and not b[n].get_text().strip():
            z = _zones_differentes(a[n], b[n])
            if z:
                rouge.setdefault(n, []).extend(z)
                vert.setdefault(n, []).extend(z)
                visuel.append(n + 1)
    total = max(a.page_count, b.page_count)
    pages = [n for n in range(total) if n in rouge or n in vert or n >= min(a.page_count, b.page_count)]
    res = mu.open()
    p = res.new_page(width=842, height=595)
    ech = lambda s: (s[:160] + "…" if len(s) > 160 else s).replace("&", "&amp;").replace("<", "&lt;")
    lignes = "".join(f"<p><b>Page {pg}</b> : " + (f"<span style='color:#b3261e'><s>{ech(x)}</s></span> " if x else "") +
                     (f"<span style='color:#1b7a3d'>{ech(y)}</span>" if y else "") + "</p>" for pg, x, y in resume[:60])
    if visuel:
        lignes += f"<p>Différences visibles sur les pages scannées : {', '.join(map(str, visuel))}</p>"
    if len(resume) > 60:
        lignes += f"<p>… et {len(resume) - 60} autres différences, marquées sur les pages suivantes.</p>"
    if a.page_count != b.page_count:
        lignes = f"<p>Nombre de pages : {a.page_count} avant, {b.page_count} après.</p>" + lignes
    html = (f"<h2 style='color:#17336B'>Comparaison</h2><p><b>Avant :</b> {ech(nom_a)}<br/><b>Après :</b> {ech(nom_b)}</p>"
            f"<p><b>{len(resume) + len(visuel)} différence(s)</b>. En rouge, ce qui a été retiré. En vert, ce qui a été ajouté.</p>{lignes}"
            if resume or visuel or a.page_count != b.page_count else
            f"<h2 style='color:#17336B'>Comparaison</h2><p>{ech(nom_a)} et {ech(nom_b)} : aucune différence trouvée.</p>")
    p.insert_htmlbox(mu.Rect(40, 36, 802, 560), html, css="*{font-family:sans-serif;font-size:11px} h2{font-size:22px}")
    for n in pages:
        p = res.new_page(width=842, height=595)
        for d, marques, x0, titre, c in ((a, rouge, 20, f"Avant · page {n + 1}", (.85, .15, .1)), (b, vert, 431, f"Après · page {n + 1}", (.1, .65, .3))):
            p.insert_text((x0, 22), titre, fontsize=10)
            if n >= d.page_count:
                p.insert_text((x0 + 120, 300), "(page absente)", fontsize=12, color=(.5, .5, .5))
                continue
            pg = d[n]
            r = pg.rect
            k = min(391 / r.width, 545 / r.height)
            q = mu.Rect(x0, 32, x0 + r.width * k, 32 + r.height * k)
            p.insert_image(q, stream=pg.get_pixmap(dpi=130).tobytes("jpeg", jpg_quality=80))
            p.draw_rect(q, color=(.7, .7, .7), width=.6)
            for z in marques.get(n, []):
                p.draw_rect(mu.Rect(x0 + z.x0 * k, 32 + z.y0 * k, x0 + z.x1 * k, 32 + z.y1 * k), color=c, fill=c, fill_opacity=.3, width=.4)
    suivi(3, 3)
    return res, len(resume) + len(visuel)


def _zones_differentes(p, q, pas=12):
    a, b = (x.get_pixmap(dpi=50, colorspace=mu.csGRAY, alpha=False) for x in (p, q))
    w, h = min(a.width, b.width), min(a.height, b.height)
    A, B, sa, sb = bytes(a.samples), bytes(b.samples), a.stride, b.stride
    k, z = 72 / 50, []
    for y in range(0, h, pas):
        for x in range(0, w, pas):
            ecart = max(sum(abs(i - j) for i, j in zip(A[(y + t) * sa + x:(y + t) * sa + min(x + pas, w)], B[(y + t) * sb + x:(y + t) * sb + min(x + pas, w)]))
                        for t in range(min(pas, h - y)))
            if ecart > 45 * pas / 2:
                z.append(mu.Rect(x * k, y * k, min(x + pas, w) * k, min(y + pas, h) * k))
    return z


# ---------------------------------------------------------------- données et reçus
MOTIFS = {"E-mail": r"[\w.+-]+@[\w-]+\.[\w.-]*\w", "Téléphone": r"(?<!\d)(?:\+33 ?|0)[1-9](?:[ .-]?\d{2}){4}(?!\d)",
          "Date": r"(?<!\d)\d{1,2}[/.-]\d{1,2}[/.-](?:\d{4}|\d{2})(?!\d)|\b\d{1,2}(?:er)? (?:janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre) \d{4}",
          "Montant": r"(?<![\d,.])\d{1,3}(?:[ \u00a0\u202f.]?\d{3})*,\d{2} ?(?:€|EUR|euros?)|(?:€ ?)\d+[.,]\d{2}",
          "SIRET": r"(?<!\d)\d{3} ?\d{3} ?\d{3} ?\d{5}(?!\d)", "Site web": r"(?:https?://|www\.)[^\s<>()]+"}


def informations(doc):
    vus, res = set(), []
    for p in doc:
        t = p.get_text(sort=True)
        for k, r in MOTIFS.items():
            for x in re.findall(r, t, re.I):
                x = x.strip().rstrip(".,;")
                if (k, x) not in vus:
                    vus.add((k, x))
                    res.append((k, x, p.number + 1))
    return res


def donnees_formulaire(doc):
    r = {}
    for p in doc:
        for w in p.widgets() or []:
            if w.field_type in (mu.PDF_WIDGET_TYPE_BUTTON, mu.PDF_WIDGET_TYPE_SIGNATURE):
                continue
            v = w.field_value
            if w.field_type == mu.PDF_WIDGET_TYPE_CHECKBOX:
                v = "Non" if v in ("Off", False, "", None) else "Oui"
            if w.field_type != mu.PDF_WIDGET_TYPE_RADIOBUTTON or v not in ("Off", False, "", None):
                r[w.field_name] = v or ""
    return r


def montant(t):
    t = re.sub(r"[^\d,.-]", "", t)
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    try:
        return round(float(t), 2)
    except ValueError:
        return None


_NB = r"(\d{1,3}(?:[ \u00a0\u202f]\d{3})*[.,]\d{2}|\d+[.,]\d{2})"


def lire_recu(texte):
    """Commerce, date, total et TVA d'un ticket. À vérifier par l'utilisateur."""
    L = [re.sub(r"\s+", " ", l).strip() for l in texte.splitlines() if l.strip()]
    r = dict(commerce=next((l for l in L[:8] if len(re.findall(r"[A-Za-zÀ-ÿ]", l)) >= 4 and not re.search(
        r"ticket|facture|re[cç]u|bienvenue|bonjour|client|copie|duplicata|total|montant|payer|€|\d[.,]\d\d", l, re.I)), ""), date="", total=None, tva=None)
    for d in re.finditer(r"(?<!\d)(?<!\d )(\d{1,2})([/.\- ])(\d{1,2})\2(20\d{2}|\d{2})(?![\d])", texte):
        if 1 <= int(d[1]) <= 31 and 1 <= int(d[3]) <= 12:
            r["date"] = f"{int(d[1]):02}/{int(d[3]):02}/{d[4] if len(d[4]) == 4 else '20' + d[4]}"
            break
    cand = []
    for i, l in enumerate(L):
        nb = [montant(x) for x in re.findall(_NB, l)] or ([montant(x) for x in re.findall(_NB, L[i + 1])] if i + 1 < len(L) and re.fullmatch(
            r"\W*(total|net)[^\d]*", l, re.I) else [])
        if not nb:
            continue
        if re.search(r"t\.?v\.?a", l, re.I) and not re.search(r"ttc", l, re.I):
            if r["tva"] is None and len(nb) > 0:
                r["tva"] = min(nb) if re.search(r"%", l) and len(nb) > 1 else nb[-1]
            continue
        poids = 4 if re.search(r"ttc|net [aà] payer|[aà] payer", l, re.I) else 3 if re.search(r"\btotal\b", l, re.I) and not re.search(
            r"sous|hors|\bht\b|remise|article", l, re.I) else 2 if re.search(r"\b(cb|carte|esp[eè]ces|montant|paiement)\b", l, re.I) and not re.search(
            r"rendu", l, re.I) else 0
        if poids:
            cand.append((poids, max(nb)))
    if cand:
        r["total"] = max(cand)[1]
    else:
        t = [montant(x) for x in re.findall(_NB, texte)]
        r["total"] = max(t) if t else None
    return r


# ---------------------------------------------------------------- texte collé (réponse d'une IA) vers PDF
def texte_en_pdf(texte):
    """Met en page un texte simple ou « markdown » (titres, listes, gras), comme en renvoient Claude et ChatGPT."""
    import html
    L, corps, liste = texte.replace("\r", "").split("\n"), [], None
    gras = lambda s: re.sub(r"(?<!\*)\*([^*\s][^*]*)\*(?!\*)", r"<i>\1</i>", re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(s, False)))

    def fin():
        nonlocal liste
        if liste:
            corps.append(f"</{liste}>")
            liste = None
    i = 0
    while i < len(L):
        l = L[i].rstrip()
        t = re.match(r"(#{1,4})\s+(.*)", l)
        p = re.match(r"\s*[-*•]\s+(.*)", l)
        o = re.match(r"\s*(\d+)[.)]\s+(.*)", l)
        if l.lstrip().startswith("|") and i + 1 < len(L) and re.fullmatch(r"\s*\|?[\s:|-]+\|?\s*", L[i + 1]):
            fin()
            rangs = [l]
            i += 2
            while i < len(L) and L[i].lstrip().startswith("|"):
                rangs.append(L[i])
                i += 1
            corps.append("<table>" + "".join("<tr>" + "".join(f"<{'th' if k == 0 else 'td'}>{gras(c.strip())}</{'th' if k == 0 else 'td'}>" for c in r.strip().strip("|").split("|"))
                                             + "</tr>" for k, r in enumerate(rangs)) + "</table>")
            continue
        if t:
            fin()
            corps.append(f"<h{len(t[1])}>{gras(t[2])}</h{len(t[1])}>")
        elif p or o:
            g = "ul" if p else "ol"
            if liste != g:
                fin()
                corps.append(f"<{g}>" if p else f'<ol start="{o[1]}">')
                liste = g
            corps.append(f"<li>{gras((p or o)[1 if p else 2])}</li>")
        elif re.fullmatch(r"\s*([-*_])(\s*\1){2,}\s*", l):
            fin()
            corps.append("<hr/>")
        elif l.strip():
            fin()
            corps.append(f"<p>{gras(l.strip())}</p>")
        else:
            fin()
        i += 1
    fin()
    if not corps:
        raise m.Refus("Il n'y a pas de texte à mettre en page.")
    css = ("*{font-family:sans-serif;font-size:11px;line-height:1.45} h1{font-size:21px;color:#17336B} h2{font-size:16px;color:#17336B} h3,h4{font-size:13px}"
           "p{margin:0 0 7px 0} table{margin:6px 0} td,th{border:1px solid #B9C2D0;padding:4px} th{background-color:#EDF2FA}")
    return html_en_pdf("".join(corps), css)


def html_en_pdf(corps, css="", base=None, marge=56):
    import io
    b = io.BytesIO()
    st = mu.Story(corps, user_css=css, archive=mu.Archive(base) if base else None)
    w = mu.DocumentWriter(b)
    pap = mu.paper_rect("a4")
    suite, n = 1, 0
    while suite and n < 3000:
        dev = w.begin_page(pap)
        suite, _ = st.place(pap + (marge, marge, -marge, -marge))
        st.draw(dev)
        w.end_page()
        n += 1
    w.close()
    return mu.open(stream=b.getvalue(), filetype="pdf")

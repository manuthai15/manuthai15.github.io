"""PDF vers Word. Page simple : texte qui coule, vrais paragraphes et vrais tableaux.
Page composée (colonnes, fonds de couleur…) : chaque bloc à sa place exacte, modifiable, sur le décor d'origine."""
import io
import re

import pymupdf as mu
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Emu, Pt, RGBColor

import moteur as m

NOMS = {"arial": "Arial", "helvetica": "Arial", "nimbussans": "Arial", "calibri": "Calibri", "timesnewroman": "Times New Roman", "times": "Times New Roman", "verdana": "Verdana", "tahoma": "Tahoma",
        "georgia": "Georgia", "segoeui": "Segoe UI", "couriernew": "Courier New", "courier": "Courier New", "trebuchet": "Trebuchet MS", "comicsans": "Comic Sans MS", "cambria": "Cambria", "garamond": "Garamond",
        "aptos": "Aptos", "roboto": "Roboto", "leelawadee": "Leelawadee UI"}


def propre(t):
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", t)


def police(s):
    n = re.sub(r"^[A-Z]{6}\+", "", s["font"])
    c = re.sub(r"[^a-z]", "", n.lower())
    for k, v in NOMS.items():
        if c.startswith(k):
            return v
    return {"sans": "Arial", "serif": "Times New Roman", "mono": "Courier New"}[m._famille(n.lower(), s["flags"])]


class Ligne:
    def __init__(self, spans, r, base):
        self.s, self.r, self.base = spans, mu.Rect(r), base
        g = max(spans, key=lambda s: len(s["text"].strip()))
        self.t, self.style = g["size"], (police(g), g["flags"] & 18, g["color"])
        self.texte = "".join(s["text"] for s in spans)


def lignes(page):
    """Lignes horizontales telles qu'on les voit. Renvoie aussi s'il reste du texte incliné."""
    res, incline = [], False
    for b in page.get_text("dict", flags=mu.TEXT_PRESERVE_WHITESPACE)["blocks"]:
        for l in b.get("lines", []):
            sp = [s for s in l["spans"] if s["text"]]
            if not "".join(s["text"] for s in sp).strip():
                continue
            if m._vecteur(l["dir"], page.rotation_matrix).x < .99:
                incline = True
                continue
            res.append(Ligne(sp, m.vers_vue(page, l["bbox"]), m.vers_vue(page, sp[0]["origin"]).y))
    res.sort(key=lambda l: (round(l.base, 1), l.r.x0))
    fus = []
    for l in res:       # morceaux d'une même ligne séparés par une simple espace
        p = next((q for q in reversed(fus[-6:]) if abs(q.base - l.base) < 1.2 and -1 <= l.r.x0 - q.r.x1 < max(l.t, q.t) * .7), None)
        if p:
            if l.r.x0 - p.r.x1 > l.t * .12 and not p.texte.endswith(" ") and not l.texte.startswith(" "):
                l.s = [dict(l.s[0], text=" ")] + l.s
            q = Ligne(p.s + l.s, p.r | l.r, p.base)
            fus[fus.index(p)] = q
        else:
            fus.append(l)
    return fus, incline


def paragraphes(L):
    """Regroupe les lignes qui se suivent en paragraphes : [[lignes]]."""
    res = []
    for l in L:
        for p in reversed(res[-12:]):
            q = p[-1]
            pas = l.base - q.base
            larg = max(x.r.width for x in p)
            if not (.7 * l.t < pas < 1.75 * l.t and abs(l.t - q.t) < .7 and l.style == q.style):
                continue
            if abs(l.r.x0 - q.r.x0) > (l.t * 2.2 if len(p) == 1 else 2.5) or (len(p) > 1 and abs(pas - (q.base - p[-2].base)) > 1.5):
                continue
            mot = l.texte.strip().split(" ")[0]
            if re.match(r"\s*([•▪◦●\-–*]|\d+[.)])\s", l.texte) or len(q.texte.strip()) < 12:
                continue
            # la ligne du dessus était pleine : le premier mot de celle-ci n'y tenait pas
            if q.r.x1 + len(mot) * l.t * .5 + l.t * .25 >= max(p[0].r.x0 + larg, l.r.x1) - 1 and q.r.width > 90:
                p.append(l)
                break
        else:
            res.append([l])
    return res


def ecrire_runs(par, p):
    """Écrit les morceaux d'un paragraphe en gardant police, taille, couleur, gras et italique."""
    morceaux = []
    for i, l in enumerate(p):
        for j, s in enumerate(l.s):
            morceaux.append([s["text"], s])
        if i < len(p) - 1:
            t = morceaux[-1][0].rstrip()
            suite = p[i + 1].texte.lstrip()[:1]
            morceaux[-1][0] = t[:-1] if t.endswith(("-", "\u00ad")) and len(t) > 1 and t[-2].isalpha() and suite.islower() else t + " "
    if morceaux:
        morceaux[0][0] = morceaux[0][0].lstrip()
        morceaux[-1][0] = morceaux[-1][0].rstrip()
    prec = None
    for t, s in morceaux:
        t = propre(t)
        if not t:
            continue
        cle = (police(s), round(s["size"] * 2) / 2, s["flags"] & 18, s["color"])
        if prec and prec[0] == cle:
            prec[1].text += t
            continue
        r = par.add_run(t)
        r.font.name, r.font.size = cle[0], Pt(max(1, cle[1]))
        r._r.get_or_add_rPr().rFonts.set(qn("w:cs"), cle[0])
        r._r.rPr.rFonts.set(qn("w:eastAsia"), cle[0])
        n = s["font"].lower()
        r.bold, r.italic = bool(s["flags"] & 16) or "bold" in n, bool(s["flags"] & 2) or "italic" in n or "oblique" in n
        r.font.color.rgb = RGBColor(*(round(c * 255) for c in m.rgb(s["color"])))
        prec = (cle, r)


def serrer(par, avant=0, apres=0, exact=None):
    f = par.paragraph_format
    f.space_before, f.space_after = Pt(max(0, round(avant, 1))), Pt(apres)
    if exact:
        f.line_spacing_rule, f.line_spacing = WD_LINE_SPACING.EXACTLY, Pt(round(exact, 1))
    else:
        f.line_spacing = 1.0
    f.widow_control = False


def pas_de(p):
    return (p[-1].base - p[0].base) / (len(p) - 1) if len(p) > 1 else p[0].t * 1.18


def decor(page, L):
    """Image de la page sans le texte repris, ou None s'il n'y a rien à montrer."""
    d = mu.open()
    d.insert_pdf(page.parent, from_page=page.number, to_page=page.number)
    q = d[0]
    with m.sans_rotation(q):
        for l in L:
            for s in l.s:
                r = mu.Rect(s["bbox"])
                r = r + (0, r.height * .3, 0, -r.height * .3) if r.width >= r.height else r + (r.width * .3, 0, -r.width * .3, 0) if q.rotation or page.rotation else r
                q.add_redact_annot(r, fill=False, cross_out=False)
        if L:
            q.apply_redactions(images=mu.PDF_REDACT_IMAGE_NONE, graphics=mu.PDF_REDACT_LINE_ART_NONE)
    px = q.get_pixmap(dpi=150, alpha=False)
    if px.is_unicolor and px.pixel(0, 0) == (255, 255, 255):
        return None
    a, b = px.tobytes("png"), px.tobytes("jpeg", jpg_quality=88)
    return a if len(a) < len(b) * 1.5 else b


def image_derriere(par, data, w, h, n):
    """Image pleine page, derrière le texte."""
    ins = par.add_run().add_picture(io.BytesIO(data), Pt(w), Pt(h))._inline
    g = ins.graphic
    anc = parse_xml(f'<wp:anchor {nsdecls("wp", "a", "pic", "r")} distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="{n}" behindDoc="1" locked="1" layoutInCell="0" allowOverlap="1">'
                    '<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionH><wp:positionV relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionV>'
                    f'<wp:extent cx="{Pt(w)}" cy="{Pt(h)}"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapNone/><wp:docPr id="{1000 + n}" name="Fond {n}"/><wp:cNvGraphicFramePr/></wp:anchor>')
    anc.append(g)
    ins.getparent().replace(ins, anc)


def composee(page, L, incline, tabs):
    """Vrai si la page a des colonnes, des fonds ou du texte sur image : on garde alors chaque bloc à sa place."""
    if incline:
        return True
    A = abs(page.rect.width * page.rect.height)
    dans = lambda r: any((t + (-4, -4, 4, 4)).contains(r) for t in tabs)
    for d in page.get_drawings():
        r = m.vers_vue(page, d["rect"])
        if d.get("fill") and abs(r.width * r.height) > A * .015 and min(d["fill"]) < .97 and not dans(r):
            return True
    H = [l for l in L if not dans(l.r)]
    cote = sum(1 for i, a in enumerate(H) for b in H[i + 1:i + 8] if abs(a.r.y0 - b.r.y0) < min(a.r.height, b.r.height) * .7 and (b.r.x0 - a.r.x1 > a.t * 1.5 or a.r.x0 - b.r.x1 > a.t * 1.5))
    if cote > max(1, len(H) * .06):
        return True
    ims = [m.vers_vue(page, i["bbox"]) for i in page.get_image_info()]
    return any(i.intersects(l.r + (2, 2, -2, -2)) for i in ims for l in H) or any(
        abs(l.r.y0 + l.r.y1 - i.y0 - i.y1) / 2 < i.height / 2 for i in ims for l in H)


def page_posee(doc, page, L, n, tout):
    r = page.rect
    fond = decor(page, L)
    for p in paragraphes(L):
        q = doc.add_paragraph()
        ecrire_runs(q, p)
        pas = pas_de(p)
        serrer(q, exact=pas if len(p) > 1 else p[0].t * 1.2)
        z = p[0].r
        for l in p[1:]:
            z = z | l.r
        haut = p[0].base - (pas if len(p) > 1 else p[0].t * 1.2) * .8
        larg, x = z.width * 1.03 + 5, z.x0
        if len(p) > 1 and max(abs(l.r.x0 + l.r.x1 - z.x0 - z.x1) for l in p) < 5 and max(l.r.x0 for l in p) - z.x0 > 3:
            q.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
            x -= (larg - z.width) / 2
        pr = q._p.get_or_add_pPr()
        f = OxmlElement("w:framePr")
        for k, v in (("w", round(larg * 20)), ("hRule", "auto"), ("wrap", "around"), ("vAnchor", "page"), ("hAnchor", "page"), ("x", max(1, round(x * 20))), ("y", max(1, round(haut * 20)))):
            f.set(qn("w:" + k), str(v))
        st = pr.find(qn("w:pStyle"))
        pr.insert(0 if st is None else 1, f)
    a = doc.add_paragraph()
    serrer(a, exact=1)
    if fond:
        image_derriere(a, fond, r.width, r.height, n + 1)


def page_simple(doc, page, L, tabs):
    r = page.rect
    hors = [l for l in L if not any((t[0] + (-3, -3, 3, 3)).contains(mu.Point((l.r.x0 + l.r.x1) / 2, (l.r.y0 + l.r.y1) / 2)) for t in tabs)]
    elems = [("p", p[0].r.y0, p) for p in paragraphes(hors)] + [("t", t[0].y0, t) for t in tabs]
    for i in page.get_image_info(xrefs=True):
        b = m.vers_vue(page, i["bbox"]) & r
        if b.width > 6 and b.height > 6 and not b.is_empty:
            elems.append(("i", b.y0, b))
    elems.sort(key=lambda e: e[1])
    s = doc.sections[-1]
    g, d = s.left_margin.pt, r.width - s.right_margin.pt
    bas = s.top_margin.pt
    for genre, y, x in elems:
        if genre == "p":
            q = doc.add_paragraph()
            ecrire_runs(q, x)
            pas = pas_de(x)
            z0, z1 = min(l.r.x0 for l in x), max(l.r.x1 for l in x)
            haut = x[0].base - pas * .8
            serrer(q, min(400, haut - bas), exact=pas if len(x) > 1 else x[0].t * 1.2)
            f = q.paragraph_format
            if abs((z0 + z1) - (g + d)) < 6 and z0 - g > 12:
                f.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif d - z1 < 4 and z0 - g > (d - g) * .4 and len(x) == 1:
                f.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            else:
                gauche = min(l.r.x0 for l in x[1:]) if len(x) > 1 else x[0].r.x0
                f.left_indent = Pt(max(0, round(gauche - g, 1)))
                if abs(x[0].r.x0 - gauche) > 1:
                    f.first_line_indent = Pt(round(x[0].r.x0 - gauche, 1))
                if len(x) > 2 and sum(abs(l.r.x1 - z1) < 1.5 for l in x[:-1]) == len(x) - 1:
                    f.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            bas = haut + pas * len(x)
        elif genre == "i":
            q = doc.add_paragraph()
            serrer(q, min(400, y - bas))
            q.add_run().add_picture(io.BytesIO(page.get_pixmap(clip=x, dpi=200, alpha=False).tobytes("png")), Pt(min(x.width, d - g)))
            q.paragraph_format.left_indent = Pt(max(0, min(x.x0 - g, d - g - min(x.width, d - g))))
            bas = x.y1
        else:
            q = doc.add_paragraph()
            serrer(q, max(0, y - bas - 2), exact=2)
            tableau(doc, page, x, L, g)
            q = doc.add_paragraph()
            serrer(q, exact=2)
            bas = x[0].y1 + 2


def tableau(doc, page, t, L, g):
    bb, xs, ys, cells = t
    nl, nc = len(ys) - 1, len(xs) - 1
    tb = doc.add_table(nl, nc)
    tb.autofit = False
    tb.style = "Table Grid"
    pr = tb._tbl.tblPr
    pr.append(parse_xml(f'<w:tblInd {nsdecls("w")} w:w="{round((bb.x0 - g) * 20)}" w:type="dxa"/>'))
    pr.append(parse_xml(f'<w:tblCellMar {nsdecls("w")}><w:left w:w="60" w:type="dxa"/><w:right w:w="60" w:type="dxa"/></w:tblCellMar>'))
    for j in range(nc):
        tb.columns[j].width = Pt(xs[j + 1] - xs[j])
        for i in range(nl):
            tb.cell(i, j).width = Pt(xs[j + 1] - xs[j])
    fonds = [(m.vers_vue(page, d["rect"]), d["fill"]) for d in page.get_drawings() if d.get("fill")]
    for i in range(nl):
        tb.rows[i].height = Pt(ys[i + 1] - ys[i] - .5)
    for (i0, j0, i1, j1), r in cells:
        c = tb.cell(i0, j0)
        if (i1, j1) != (i0, j0):
            c = c.merge(tb.cell(i1, j1))
        ici = [l for l in L if r.contains(mu.Point((l.r.x0 + l.r.x1) / 2, (l.r.y0 + l.r.y1) / 2))]
        for f, coul in fonds:
            k = f & r
            if not k.is_empty and k.width * k.height > .7 * r.width * r.height and min(coul) < .99:
                pr = c._tc.get_or_add_tcPr()
                for x in pr.findall(qn("w:shd")):
                    pr.remove(x)
                pr.append(parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{"".join(f"{round(v * 255):02X}" for v in coul)}"/>'))
        for k, p in enumerate(paragraphes(ici)):
            q = c.paragraphs[0] if k == 0 else c.add_paragraph()
            ecrire_runs(q, p)
            z0, z1 = min(l.r.x0 for l in p), max(l.r.x1 for l in p)
            serrer(q, max(0, p[0].r.y0 - r.y0) if k == 0 else 0)
            if r.x1 - z1 < 8 < z0 - r.x0 - 6:
                q.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            elif abs((z0 - r.x0) - (r.x1 - z1)) < 5 and z0 - r.x0 > 9:
                q.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if not ici:
            serrer(c.paragraphs[0])


def tableaux(page):
    """[(cadre, abscisses, ordonnées, cellules)] pour les tableaux tracés."""
    if page.rotation:
        return []
    try:
        T = page.find_tables(strategy="lines_strict").tables
    except Exception:
        return []
    res = []
    for t in T:
        cs = [mu.Rect(c) for c in t.cells if c]
        if len(cs) < 4:
            continue

        def bords(v):
            r = []
            for x in sorted(v):
                if not r or x - r[-1] > 3:
                    r.append(x)
            return r
        xs, ys = bords([c.x0 for c in cs] + [c.x1 for c in cs]), bords([c.y0 for c in cs] + [c.y1 for c in cs])
        pres = lambda v, x: min(range(len(v)), key=lambda i: abs(v[i] - x))
        if len(xs) < 3 or len(ys) < 3 or len(xs) > 40:
            continue
        cells, pris = [], set()
        for c in cs:
            k = (pres(ys, c.y0), pres(xs, c.x0), pres(ys, c.y1) - 1, pres(xs, c.x1) - 1)
            zone = {(i, j) for i in range(k[0], k[2] + 1) for j in range(k[1], k[3] + 1)}
            if zone and not zone & pris:
                pris |= zone
                cells.append((k, c))
        res.append((mu.Rect(t.bbox), xs, ys, cells))
    return res


def convertir(doc, suivi=lambda i, n: None):
    w = Document()
    w.styles["Normal"].font.name = "Arial"
    w._body.clear_content()
    for n, page in enumerate(doc):
        suivi(n, doc.page_count)
        r = page.rect
        s = w.sections[0] if n == 0 else w.add_section(WD_SECTION.NEW_PAGE)
        k = min(1, 1580 / max(r.width, r.height))       # Word limite la page à 55,8 cm
        s.page_width, s.page_height = Pt(r.width * k), Pt(r.height * k)
        s.header_distance = s.footer_distance = Pt(0)
        L, incline = lignes(page)
        T = tableaux(page)
        # un cadre décoratif autour du texte n'est pas un tableau
        if k < 1 or composee(page, L, incline, [t[0] for t in T]):
            s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Pt(10)
            page_posee(w, page, L if k == 1 else [], n, doc)
        else:
            z = [l.r for l in L] + [t[0] for t in T] + [m.vers_vue(page, i["bbox"]) & r for i in page.get_image_info()]
            z = [x for x in z if not x.is_empty]
            g = min([x.x0 for x in z], default=56)
            s.left_margin = Pt(max(8, min(g, r.width / 2)))
            s.right_margin = Pt(max(8, min(r.width - max([x.x1 for x in z], default=r.width - 56) - 4, g + 10, r.width / 3)))
            s.top_margin = Pt(max(8, min([x.y0 for x in z] + [72]) - 4))
            s.bottom_margin = Pt(8)
            page_simple(w, page, L, T)
            if not z:
                w.add_paragraph()
    b = io.BytesIO()
    w.save(b)
    return b.getvalue()

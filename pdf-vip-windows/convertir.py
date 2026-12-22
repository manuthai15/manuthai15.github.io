"""Conversions : PDF vers Word, Excel, PowerPoint, images, EPUB, HTML, RTF, texte ; et tout vers PDF."""
import html
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

import pymupdf as mu

import moteur as m
import outils

FORMATS = {"Word (.docx)": "docx", "Excel (.xlsx)": "xlsx", "PowerPoint (.pptx)": "pptx", "Images PNG": "png", "Images JPEG": "jpg",
           "Livre numérique EPUB (.epub)": "epub", "Page web HTML (.html)": "html", "Texte enrichi RTF (.rtf)": "rtf", "Texte simple (.txt)": "txt"}
BUREAU = (".docx", ".doc", ".odt", ".rtf", ".xlsx", ".xls", ".ods", ".pptx", ".ppt", ".odp")
AUTRES = (".txt", ".md", ".csv", ".html", ".htm", ".epub", ".svg", ".xps", ".cbz")
ENTREES = (".pdf",) + m.IMAGES + BUREAU + AUTRES


def convertir(doc, fmt, dossier, base, dpi=200, suivi=lambda i, n: None):
    """Renvoie la liste des fichiers créés."""
    if fmt in ("png", "jpg"):
        res = []
        z = len(str(doc.page_count))
        for p in doc:
            suivi(p.number, doc.page_count)
            c = m.nom_libre(os.path.join(dossier, f"{base}.{fmt}" if doc.page_count == 1 else f"{base} - page {p.number + 1:0{z}d}.{fmt}"))
            px = p.get_pixmap(dpi=dpi, alpha=False)
            m.ecrire(c, px.tobytes("png") if fmt == "png" else px.tobytes("jpeg", jpg_quality=90))
            res.append(c)
        return res
    c = m.nom_libre(os.path.join(dossier, f"{base}.{fmt}"))
    data = globals()["en_" + fmt](doc, base, suivi)
    m.ecrire(c, data)
    return [c]


def en_txt(doc, base, suivi):
    return ("\ufeff" + "\r\n\r\n".join("\r\n".join(p.get_text(sort=True).rstrip().splitlines()) for p in doc)).encode("utf-8")


# ---------------------------------------------------------------- Word
def en_docx(doc, base, suivi):
    import logging
    logging.disable(logging.CRITICAL)
    d = tempfile.mkdtemp()
    try:
        from pdf2docx import Converter
        src, dst = os.path.join(d, "a.pdf"), os.path.join(d, "a.docx")
        with open(src, "wb") as f:
            f.write(doc.tobytes(garbage=3, encryption=mu.PDF_ENCRYPT_NONE))
        suivi(0, 2)
        c = Converter(src)
        try:
            c.convert(dst, multi_processing=False, ignore_page_error=False)
        finally:
            c.close()
        suivi(1, 2)
        with open(dst, "rb") as f:
            data = f.read()
        if _texte_docx(data) >= .8 * len(re.sub(r"\s", "", "".join(p.get_text() for p in doc))):
            return data
    except Exception:
        pass
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return _docx_simple(doc)


def _texte_docx(data):
    x = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode()
    return len(re.sub(r"\s", "", html.unescape("".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", x)))))


def _paragraphes(page):
    """Blocs dans l'ordre de lecture : ("texte", [spans]) ou ("image", octets, largeur)."""
    for b in sorted(page.get_text("dict", flags=mu.TEXT_PRESERVE_IMAGES | mu.TEXT_PRESERVE_WHITESPACE)["blocks"], key=lambda b: (round(b["bbox"][1] / 6), b["bbox"][0])):
        if b["type"] == 1:
            if b["width"] > 8 and b["height"] > 8:
                yield "image", b["image"], b["bbox"][2] - b["bbox"][0]
            continue
        sp = []
        for l in b["lines"]:
            if sp and not sp[-1]["text"].endswith((" ", "-")):
                sp.append(dict(sp[-1], text=" "))
            sp += [s for s in l["spans"] if s["text"]]
        if "".join(s["text"] for s in sp).strip():
            yield "texte", sp, None


def _propre(t):
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", t)


def _png(data):
    px = mu.Pixmap(data)
    if px.colorspace is None or px.colorspace.n > 3:
        px = mu.Pixmap(mu.csRGB, px)
    return px.tobytes("png")


def _docx_simple(doc):
    import docx
    from docx.shared import Pt, RGBColor
    d = docx.Document()
    for p in doc:
        for g, x, larg in _paragraphes(p):
            if g == "image":
                try:
                    d.add_picture(io.BytesIO(_png(x)), width=Pt(min(larg, 430)))
                except Exception:
                    pass
                continue
            q = d.add_paragraph()
            for s in x:
                r = q.add_run(_propre(s["text"]))
                r.font.size = Pt(max(5, round(s["size"], 1)))
                r.bold, r.italic = bool(s["flags"] & 16), bool(s["flags"] & 2)
                r.font.color.rgb = RGBColor(*(int(c * 255) for c in m.rgb(s["color"])))
        if p.number < doc.page_count - 1:
            d.add_page_break()
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


# ---------------------------------------------------------------- Excel
def _valeur(t):
    t = _propre(t or "").strip()
    c = re.sub(r"[ \u00a0\u202f]", "", t)
    if re.fullmatch(r"-?\d{1,15}", c) and not re.match(r"-?0\d", c) and not re.fullmatch(r"\d{2}(?: \d{2}){2,}", t):
        return int(c), None
    k = re.fullmatch(r"(-?\d+(?:\.\d{3})*,\d+|-?\d+\.\d+)(€|%|EUR)?|(-?\d+)(€|%|EUR)", c)
    if k:
        n = k[1] or k[3]
        n = float(n.replace(".", "").replace(",", ".") if "," in n else n)
        u = k[2] or k[4]
        return (n / 100, "0.00%") if u == "%" else (n, '#,##0.00 "€"' if u else None)
    return ("'" + t if t and t[0] in "=+@" and not c[1:2].isdigit() else t), None


def _colonnes(page):
    """Sans tableau tracé : range les mots en colonnes d'après leur position."""
    lignes = {}
    for w in page.get_text("words"):
        r = m.vers_vue(page, w[:4])
        lignes.setdefault(round((r.y0 + r.y1) / 2 / 5), []).append((r.x0, r.x1, w[4], r.height))
    cles, fus = sorted(lignes), []
    for k in cles:
        if fus and k - fus[-1][0] <= 1:
            fus[-1][1].extend(lignes[k])
        else:
            fus.append([k, list(lignes[k])])
    rangs = []
    for _, ws in fus:
        ws.sort()
        cel = []
        for x0, x1, t, h in ws:
            if cel and x0 - cel[-1][1] < h * .9:
                cel[-1][1], cel[-1][2] = x1, cel[-1][2] + " " + t
            else:
                cel.append([x0, x1, t])
        rangs.append(cel)
    bords = []
    for x in sorted(c[0] for r in rangs for c in r):
        if not bords or x - bords[-1] > 14:
            bords.append(x)
    res = []
    for r in rangs:
        l = [""] * len(bords)
        for x0, _, t in r:
            i = max(k for k, b in enumerate(bords) if b <= x0 + .01)
            l[i] = (l[i] + " " + t).strip()
        res.append(l)
    return res


def tableaux(page):
    try:
        t = [x.extract() for x in page.find_tables().tables]
    except Exception:
        t = []
    return [x for x in t if len(x) > 1 and max(map(len, x)) > 1]


def en_xlsx(doc, base, suivi, seulement_tableaux=False, classeur=None, prefixe=""):
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    wb = classeur or openpyxl.Workbook()
    if classeur is None:
        wb.remove(wb.active)
    trait = Side(style="thin", color="C3CCDA")
    for p in doc:
        suivi(p.number, doc.page_count)
        ts = tableaux(p)
        lots = [(f"P{p.number + 1} tableau {i + 1}" if len(ts) > 1 else f"Page {p.number + 1}", t, True) for i, t in enumerate(ts)]
        if not ts and not seulement_tableaux:
            c = _colonnes(p)
            if c:
                lots = [(f"Page {p.number + 1}", c, False)]
        for nom, t, vrai in lots:
            nom = re.sub(r"[\[\]:*?/\\]", " ", f"{prefixe}{nom}")[:31]
            k = 2
            while nom in wb.sheetnames:
                nom, k = nom[:27] + f" ({k})", k + 1
            f = wb.create_sheet(nom)
            for i, r in enumerate(t, 1):
                for j, v in enumerate(r, 1):
                    v, fm = _valeur(v)
                    c = f.cell(i, j, v if v != "" else None)
                    if fm:
                        c.number_format = fm
                    if vrai:
                        c.border = Border(trait, trait, trait, trait)
                        c.alignment = Alignment(wrap_text=True, vertical="top")
                        if i == 1:
                            c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="EDF2FA")
            for col in f.columns:
                L = max((max(map(len, str(c.value).split("\n"))) for c in col if c.value is not None), default=6)
                f.column_dimensions[col[0].column_letter].width = max(8, min(55, L + 3))
    if classeur is not None:
        return wb
    if not wb.sheetnames:
        wb.create_sheet("Vide")["A1"] = "Aucun texte dans ce PDF. S'il est scanné, lance d'abord l'OCR."
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


# ---------------------------------------------------------------- PowerPoint
def en_pptx(doc, base, suivi):
    """Le décor de chaque page en image de fond, et le texte par-dessus, modifiable."""
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Pt
    pr = Presentation()
    r0 = doc[0].rect
    pr.slide_width, pr.slide_height = Pt(r0.width), Pt(r0.height)
    fond = mu.open(stream=doc.tobytes(encryption=mu.PDF_ENCRYPT_NONE), filetype="pdf")
    for n in range(doc.page_count):
        suivi(n, doc.page_count)
        page, r = doc[n], doc[n].rect
        k = min(r0.width / r.width, r0.height / r.height)
        dx, dy = (r0.width - r.width * k) / 2, (r0.height - r.height * k) / 2
        lignes = [l for l in m.lignes_de_texte(page)]
        droit = [l for l in lignes if m._vecteur(l["dir"], page.rotation_matrix).x > .99]
        f = fond[n]
        with m.sans_rotation(f):
            for l in droit:
                q = l["rect"]
                if abs(l["dir"][0]) > .9:
                    q = q + (0, q.height * .3, 0, -q.height * .3)
                else:
                    q = q + (q.width * .3, 0, -q.width * .3, 0)
                f.add_redact_annot(q, fill=False, cross_out=False)
            if droit:
                f.apply_redactions(images=mu.PDF_REDACT_IMAGE_NONE, graphics=mu.PDF_REDACT_LINE_ART_NONE)
        s = pr.slides.add_slide(pr.slide_layouts[6])
        s.shapes.add_picture(io.BytesIO(fond[n].get_pixmap(dpi=150, alpha=False).tobytes("jpeg", jpg_quality=88)), Pt(dx), Pt(dy), Pt(r.width * k), Pt(r.height * k))
        for l in droit:
            v = l["vue"]
            t = s.shapes.add_textbox(Pt(dx + v.x0 * k), Pt(dy + v.y0 * k), Pt(v.width * k * 1.08 + 4), Pt(v.height * k))
            tf = t.text_frame
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
            tf.word_wrap = False
            q = tf.paragraphs[0].add_run()
            q.text = _propre(l["texte"].rstrip())
            q.font.size, q.font.bold, q.font.italic = Pt(max(1, round(l["taille"] * k, 1))), l["gras"], l["italique"]
            q.font.name = {"sans": "Arial", "serif": "Times New Roman", "mono": "Courier New"}[l["famille"]]
            q.font.color.rgb = RGBColor(*(int(c * 255) for c in l["couleur"]))
    b = io.BytesIO()
    pr.save(b)
    return b.getvalue()


# ---------------------------------------------------------------- HTML, EPUB, RTF
def en_html(doc, base, suivi):
    corps = []
    for p in doc:
        suivi(p.number, doc.page_count)
        corps.append(p.get_text("html"))
    return (f'<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>{html.escape(base)}</title><style>body{{background:#e9edf3;margin:0}}'
            'body>div{background:white;margin:20px auto;position:relative;box-shadow:0 1px 6px #0003}</style></head><body>'
            + "\n".join(corps) + "</body></html>").encode("utf-8")


def en_epub(doc, base, suivi):
    b, ims, chap = io.BytesIO(), {}, []
    e = html.escape
    for p in doc:
        suivi(p.number, doc.page_count)
        h = []
        for g, x, larg in _paragraphes(p):
            if g == "image":
                try:
                    nom = f"i{p.number + 1}-{len(ims) + 1}.png"
                    ims[nom] = _png(x)
                    h.append(f'<p><img src="{nom}" alt=""/></p>')
                except Exception:
                    pass
                continue
            t = max(s["size"] for s in x)
            bal = "h2" if t >= 17 else "h3" if t >= 14 else "p"
            h.append(f"<{bal}>" + "".join(("<b>" if s["flags"] & 16 else "") + e(_propre(s["text"])) + ("</b>" if s["flags"] & 16 else "") for s in x) + f"</{bal}>")
        chap.append("\n".join(h) or "<p>&#160;</p>")
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip")
        z.writestr("META-INF/container.xml", '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
                   '<rootfile full-path="c.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        pages = range(1, len(chap) + 1)
        import uuid
        from datetime import datetime, timezone
        z.writestr("c.opf", '<?xml version="1.0" encoding="utf-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
                   f'<dc:identifier id="id">urn:uuid:{uuid.uuid4()}</dc:identifier><dc:title>{e(base)}</dc:title><dc:language>fr</dc:language><meta property="dcterms:modified">{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}</meta></metadata>'
                   '<manifest><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>' + "".join(f'<item id="p{i}" href="p{i}.xhtml" media-type="application/xhtml+xml"/>' for i in pages)
                   + "".join(f'<item id="im{k}" href="{n}" media-type="image/png"/>' for k, n in enumerate(ims)) + "</manifest><spine>" + "".join(f'<itemref idref="p{i}"/>' for i in pages) + "</spine></package>")
        tete = '<?xml version="1.0" encoding="utf-8"?><!DOCTYPE html><html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="fr"><head><title>%s</title><style>img{max-width:100%%}</style></head><body>' % e(base)
        z.writestr("nav.xhtml", tete + '<nav epub:type="toc"><ol>' + "".join(f'<li><a href="p{i}.xhtml">Page {i}</a></li>' for i in pages) + "</ol></nav></body></html>")
        for i, c in zip(pages, chap):
            z.writestr(f"p{i}.xhtml", tete + c + "</body></html>")
        for n, d in ims.items():
            z.writestr(n, d)
    return b.getvalue()


def en_rtf(doc, base, suivi):
    def t(s):
        r = []
        for c in _propre(s):
            o = ord(c)
            if c in "\\{}":
                r.append("\\" + c)
            elif o < 128:
                r.append(c)
            else:
                u = c.encode("utf-16-le")
                r += [f"\\u{int.from_bytes(u[k:k + 2], 'little', signed=True)}?" for k in range(0, len(u), 2)]
        return "".join(r)
    coul, corps = {}, []
    for p in doc:
        suivi(p.number, doc.page_count)
        for g, x, larg in _paragraphes(p):
            if g == "image":
                try:
                    d = _png(x)
                    px = mu.Pixmap(d)
                    corps.append(f"\\pard{{\\pict\\pngblip\\picw{px.width}\\pich{px.height}\\picwgoal{int(larg * 20)}\\pichgoal{int(larg * 20 * px.height / px.width)} {d.hex()}}}\\par\n")
                except Exception:
                    pass
                continue
            c = "\\pard\\sa120 "
            for s in x:
                k = coul.setdefault(s["color"], len(coul) + 1)
                f = {"sans": 0, "serif": 1, "mono": 2}[m._famille(s["font"].lower(), s["flags"])]
                c += f"{{\\f{f}\\fs{round(s['size'] * 2)}\\cf{k}" + ("\\b" if s["flags"] & 16 else "") + ("\\i" if s["flags"] & 2 else "") + f" {t(s['text'])}}}"
            corps.append(c + "\\par\n")
        if p.number < doc.page_count - 1:
            corps.append("\\page\n")
    table = "".join(f"\\red{(c >> 16) & 255}\\green{(c >> 8) & 255}\\blue{c & 255};" for c in coul)
    return ("{\\rtf1\\ansi\\deff0{\\fonttbl{\\f0 Arial;}{\\f1 Times New Roman;}{\\f2 Courier New;}}{\\colortbl;" + table + "}\n" + "".join(corps) + "}").encode("ascii")


# ---------------------------------------------------------------- tout vers PDF
_PS = r"""
$ErrorActionPreference='Stop'; $s=$env:VIP_SRC; $d=$env:VIP_DST; $e=[IO.Path]::GetExtension($s).ToLower()
if ('.docx','.doc','.odt','.rtf' -contains $e) { $a=New-Object -ComObject Word.Application; $a.Visible=$false; $a.DisplayAlerts=0
 try { $x=$a.Documents.Open($s,$false,$true); $x.ExportAsFixedFormat($d,17); $x.Close(0) } finally { $a.Quit(0) } }
elseif ('.xlsx','.xls','.ods' -contains $e) { $a=New-Object -ComObject Excel.Application; $a.Visible=$false; $a.DisplayAlerts=$false
 try { $x=$a.Workbooks.Open($s,0,$true); $x.ExportAsFixedFormat(0,$d); $x.Close($false) } finally { $a.Quit() } }
else { $a=New-Object -ComObject PowerPoint.Application
 try { $x=$a.Presentations.Open($s,-1,0,0); $x.SaveAs($d,32); $x.Close() } finally { $a.Quit() } }
"""


def powershell(script, env=None, delai=180):
    return subprocess.run(["powershell", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-Command", script], env=dict(os.environ, **(env or {})),
                          capture_output=True, timeout=delai, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _libreoffice():
    for c in (shutil.which("soffice"), r"C:\Program Files\LibreOffice\program\soffice.exe", r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"):
        if c and os.path.exists(c):
            return c


def _xlsx_en_pdf(chemin):
    """Sans Office : chaque feuille devient un tableau, en paysage si elle est large."""
    import datetime
    import openpyxl
    wb = openpyxl.load_workbook(chemin, data_only=True)
    res = mu.open()

    def texte(c):
        v = c.value
        if v is None:
            return ""
        if isinstance(v, datetime.datetime):
            return v.strftime("%d/%m/%Y" if not (v.hour or v.minute) else "%d/%m/%Y %H:%M")
        if isinstance(v, datetime.date):
            return v.strftime("%d/%m/%Y")
        if isinstance(v, bool):
            return "VRAI" if v else "FAUX"
        if isinstance(v, (int, float)):
            f = c.number_format or ""
            if "%" in f:
                return f"{v * 100:.2f}".rstrip("0").rstrip(".").replace(".", ",") + " %"
            t = f"{v:,.2f}" if "0.00" in f else f"{v:,}" if "#,##" in f else f"{v:.10g}"
            return t.replace(",", "\u00a0").replace(".", ",") + (" €" if "€" in f else "")
        return str(v)
    for f in wb.worksheets:
        L = [[(texte(c), bool(c.font and c.font.b), isinstance(c.value, (int, float))) for c in r] for r in f.iter_rows()]
        while L and not any(x[0] for x in L[-1]):
            L.pop()
        n = max((i + 1 for r in L for i, x in enumerate(r) if x[0]), default=0)
        if not n:
            continue
        L = [r[:n] for r in L]
        police, gras = mu.Font("helv"), mu.Font("hebo")
        larg = [min(230, max(24, max(max((police.text_length(p, 9) for p in r[j][0].split("\n")), default=0) for r in L) + 9)) for j in range(n)]
        pap = mu.paper_rect("a4-l" if sum(larg) > 520 else "a4")
        k = max(.35, min(1, (pap.width - 60) / sum(larg)))
        larg, t = [x * k for x in larg], 9 * k
        page, y = None, 1e9
        for r in L:
            lignes = []
            for j, (x, b, _) in enumerate(r):      # coupe les textes trop longs pour leur colonne
                q = []
                for p in x.split("\n"):
                    cur = ""
                    for mot in p.split(" "):
                        while police.text_length(mot, t) > larg[j] - 5 and len(mot) > 1:
                            z = next((i for i in range(len(mot), 1, -1) if police.text_length(mot[:i], t) <= larg[j] - 5), 1)
                            if cur:
                                q.append(cur)
                                cur = ""
                            q.append(mot[:z])
                            mot = mot[z:]
                        if cur and police.text_length(cur + " " + mot, t) > larg[j] - 5:
                            q.append(cur)
                            cur = mot
                        else:
                            cur = (cur + " " + mot).strip()
                    q.append(cur)
                lignes.append(q)
            h = min(max(map(len, lignes)) * t * 1.25 + 5 * k, pap.height - 90)
            if y + h > pap.height - 30:
                page = res.new_page(width=pap.width, height=pap.height)
                outils.poser(page, (30, 32), f.title, 11, (.09, .2, .42))
                y = 42
            x0 = 30
            for j, q in enumerate(lignes):
                page.draw_rect((x0, y, x0 + larg[j], y + h), color=(.76, .8, .86), width=.4)
                for i, p in enumerate(q):
                    if p and (i + 1) * t * 1.25 <= h:
                        dx = larg[j] - 3 - police.text_length(p, t) if r[j][2] else 3
                        pol = outils._police(p)
                        if r[j][1] and pol[1] is None:
                            page.insert_text((x0 + dx, y + t * (1.1 + i * 1.25)), p, fontname="hebo", fontsize=t)
                        else:
                            outils.poser(page, (x0 + dx, y + t * (1.1 + i * 1.25)), p, t, police=pol)
                x0 += larg[j]
            y += h
    if not res.page_count:
        raise m.Refus("Ce classeur est vide.")
    return res


def vers_pdf(chemin):
    """Renvoie (document PyMuPDF, avertissement ou None)."""
    ext = os.path.splitext(chemin)[1].lower()
    if ext in m.IMAGES:
        with open(chemin, "rb") as f:
            return mu.open(stream=m.image_en_pdf(f.read(), ext), filetype="pdf"), None
    if ext in (".txt", ".md", ".csv"):
        with open(chemin, "rb") as f:
            b = f.read()
        for enc in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                t = b.decode(enc)
                break
            except UnicodeDecodeError:
                pass
        return outils.texte_en_pdf(t), None
    if ext in (".html", ".htm"):
        with open(chemin, "rb") as f:
            t = f.read().decode("utf-8", "replace")
        return outils.html_en_pdf(t, "", os.path.dirname(os.path.abspath(chemin))), None
    if ext in BUREAU:
        d = tempfile.mkdtemp()
        try:
            dst = os.path.join(d, "sortie.pdf")
            if sys.platform == "win32":
                try:
                    powershell(_PS, dict(VIP_SRC=os.path.abspath(chemin), VIP_DST=dst))
                except subprocess.TimeoutExpired:
                    pass
            lo = _libreoffice()
            if not os.path.exists(dst) and lo:
                src = os.path.join(d, "sortie" + ext)
                shutil.copy(chemin, src)
                try:
                    subprocess.run([lo, f"-env:UserInstallation=file:///{d.replace(os.sep, '/').lstrip('/')}/profil", "--headless", "--convert-to", "pdf", "--outdir", d, src],
                                   capture_output=True, timeout=180, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                except subprocess.TimeoutExpired:
                    pass
            if os.path.exists(dst) and os.path.getsize(dst):
                with open(dst, "rb") as f:
                    return mu.open(stream=f.read(), filetype="pdf"), None
        finally:
            shutil.rmtree(d, ignore_errors=True)
        if ext not in (".docx", ".xlsx", ".pptx"):
            raise m.Refus(f"Pour convertir un fichier {ext}, il faut Microsoft Office ou LibreOffice (gratuit) sur cet ordinateur.")
        if ext == ".xlsx":
            return _xlsx_en_pdf(chemin), "Mise en page simplifiée : installe Microsoft Office ou LibreOffice (gratuit) pour un résultat fidèle."
        with mu.open(chemin) as x:
            return mu.open(stream=x.convert_to_pdf(), filetype="pdf"), "Mise en page simplifiée : installe Microsoft Office ou LibreOffice (gratuit) pour un résultat fidèle."
    with mu.open(chemin) as x:
        return mu.open(stream=x.convert_to_pdf(), filetype="pdf"), None

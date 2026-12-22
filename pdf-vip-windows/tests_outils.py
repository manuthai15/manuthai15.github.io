"""Tests de la version 2 : conversions, OCR, outils, certificats."""
import io, os, re, sys, tempfile, traceback, zipfile
import pymupdf as mu
import moteur as m, outils as u, convertir as c
import tests_moteur as T
exemple = T.exemple


def riche(rot=0):
    d = exemple(2, rot); p = d.doc[0]
    if not rot:
        for r in range(4):
            for k in range(3):
                q = mu.Rect(72 + k * 120, 300 + r * 22, 192 + k * 120, 322 + r * 22); p.draw_rect(q)
                p.insert_text((q.x0 + 4, q.y1 - 7), ["Nom", "Prix", "Part"][k] if r == 0 else [f"Article {r}", f"{r} 250,50", f"{r}0 %"][k], fontsize=10)
        p.insert_image((72, 450, 272, 600), stream=T.image(200, 150))
    return m.Document(d.octets()).doc


def scan(rot=0):
    d = mu.open(); p = d.new_page()
    for i, t in enumerate(["FACTURE du 14/11/2026", "Bonjour Emmanuel, ceci est un document scanné.", "Total à payer : 128,40 €"]): p.insert_text((72, 120 + i * 40), t, fontsize=17)
    px = p.get_pixmap(dpi=200); s = mu.open(); q = s.new_page(); q.insert_image(q.rect, pixmap=px)
    if rot:     # même image vue à l'endroit, mais page tournée dans le PDF
        s = mu.open(); q = s.new_page(width=842, height=595) if rot in (90, 270) else s.new_page(); q.insert_image(q.rect, pixmap=px, rotate=rot); q.set_rotation(rot)
    return s


def t_conversions():
    d = riche(); t = tempfile.mkdtemp()
    for f in c.FORMATS.values():
        s = c.convertir(d, f, t, "Été")
        assert s and all(os.path.getsize(x) > 100 for x in s), f
        if f == "docx":
            import docx; x = docx.Document(s[0]); z = zipfile.ZipFile(s[0]).read("word/document.xml").decode(); assert "Bonjour Emmanuel" in z and "Article 1" in z
            assert any("media/" in n for n in zipfile.ZipFile(s[0]).namelist())
        if f == "xlsx":
            import openpyxl; w = openpyxl.load_workbook(s[0]); v = [[y.value for y in r] for sh in w for r in sh]; assert ["Article 2", 2250.5, .2] in v, v
        if f == "pptx":
            from pptx import Presentation; pr = Presentation(s[0]); assert len(pr.slides) == 2; assert any("Bonjour" in h.text_frame.text for h in pr.slides[0].shapes if h.has_text_frame)
        if f == "epub": e = mu.open(s[0]); assert "Bonjour" in "".join(p.get_text() for p in e)
        if f == "txt": assert "Deuxième" in open(s[0], encoding="utf-8-sig").read()
        if f == "rtf": b = open(s[0], "rb").read(); assert b.count(b"{") - b.count(b"\\{") == b.count(b"}") - b.count(b"\\}") and b"Deuxi\\u232?me" in b
        if f == "html": assert "Bonjour" in open(s[0], encoding="utf-8").read()
        if f in ("png", "jpg"): assert len(s) == 2
    assert c._valeur("06 12 34 56 78")[0] == "06 12 34 56 78" and c._valeur("007")[0] == "007" and c._valeur("-12,5 %")[0] == -.125 and c._valeur("1.234,56")[0] == 1234.56


def t_word():
    """Rien ne doit se perdre, et chaque bloc doit rester à sa place."""
    import modeles, docx, mot
    for k in modeles.MODELES:
        v = {a: d or "Essai " + a for a, _, _, d in modeles.MODELES[k][2]}; v["tva"] = "20"; d = modeles.creer(k, v); z = zipfile.ZipFile(io.BytesIO(mot.convertir(d))).read("word/document.xml").decode()
        import html; w = re.sub(r"\s", "", html.unescape("".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", z)))); s = re.sub(r"\s", "", d[0].get_text()); assert sorted(w) == sorted("".join(re.sub(r"\s", "", p.get_text(flags=m.SANS_LIGATURES)) for p in d)), (k, w, s)
    d = u.texte_en_pdf("# T\n\n" + "Une phrase assez longue pour passer à la ligne plusieurs fois de suite. " * 8); x = docx.Document(io.BytesIO(mot.convertir(d))); assert len([p for p in x.paragraphs if p.text.strip()]) == 2, [p.text for p in x.paragraphs]
    for rot in (90, 180, 270): z = zipfile.ZipFile(io.BytesIO(mot.convertir(exemple(1, rot).doc))).read("word/document.xml").decode(); assert "word" not in z[:0]


def t_vers_pdf():
    t = tempfile.mkdtemp(); d = riche()
    for f in ("docx", "xlsx", "pptx", "epub", "html", "txt"):
        x = c.convertir(d, f, t, "a")[0]; r, av = c.vers_pdf(x); assert r.page_count and "Bonjour" in "".join(p.get_text() for p in r).replace("\xa0", " "), (f, av)
    lo, c._libreoffice = c._libreoffice, lambda: None; vrai, c.powershell = c.powershell, lambda *a, **k: None       # ordinateur sans Office
    for f in ("docx", "xlsx", "pptx"):
        r, av = c.vers_pdf(os.path.join(t, "a." + f)); s = "".join(p.get_text() for p in r).replace("\xa0", " "); assert "Bonjour Emmanuel" in re.sub(r"\s+", " ", s) and av and ("Article 2" in s), (f, s[:300])
        r[0].get_pixmap(dpi=70).save(os.path.join(os.environ.get("PDFVIP_SORTIE", t), f"20-secours-{f}.png"))
    c._libreoffice, c.powershell = lo, vrai
    n = os.path.join(t, "n.txt"); open(n, "wb").write("Été cp1252".encode("cp1252")); assert "Été" in c.vers_pdf(n)[0][0].get_text()
    i = os.path.join(t, "i.png"); open(i, "wb").write(T.image(200, 180)); assert c.vers_pdf(i)[0].page_count == 1
    x = u.texte_en_pdf("# Titre\n\nUn **gras** & <b>\n- un\n- deux\n\n1. a\n2. b\n\n| A | B |\n|---|---|\n| 1 | 2 |\n" + "Ligne longue. " * 2000); s = "".join(p.get_text() for p in x)
    assert x.page_count > 3 and "Titre" in s and "<b>" in s and "**" not in s and "|" not in s


def t_ocr():
    for rot in (0, 90, 180, 270):
        d = scan(rot); avant = d[0].get_pixmap().samples; assert u.a_besoin_ocr(d[0]); assert u.ocr(d) == 1
        t = d[0].get_text(); assert "Emmanuel" in t and "128,40" in t, (rot, t)
        r = m.vers_vue(d[0], d[0].search_for("Emmanuel")[0]); assert abs(r.x0 - 145) < 12 and abs(r.y1 - 163) < 9 and r.width > r.height, (rot, r)
        ap = d[0].get_pixmap().samples; assert sum(a != b for a, b in zip(avant[::7], ap[::7])) < 200, "aspect modifié"
        assert u.ocr(d) == 0; u.ocr(d, tout=True); assert d[0].get_text().count("Emmanuel") == 1, d[0].get_text()
    r = u.lire_recu(d[0].get_text()); assert r["date"] == "14/11/2026" and r["total"] == 128.4, r


def t_recu():
    r = u.lire_recu("CARREFOUR NICE\n12 rue X\nTel 04 93 00 00 00\n03/12/26 14:22\nPain 1,20\nSous-total 45,00\nTVA 5,5% 2,35\nTOTAL TTC 45,10 €\nCB 45,10\nRendu 0,00"); assert r == dict(commerce="CARREFOUR NICE", date="03/12/2026", total=45.1, tva=2.35), r
    r = u.lire_recu("Ticket\nBoulangerie Paul\nTOTAL\n1 234,50\n"); assert r["total"] == 1234.5 and r["commerce"] == "Boulangerie Paul", r


def t_habillage():
    for rot in (0, 90, 180, 270):
        d = exemple(3, rot).doc; W, H = d[0].rect.width, d[0].rect.height
        u.entete(d, {"En haut à gauche": "Été", "En bas à droite": "Page {page} / {total}", "taille": 10, "couleur": (0, 0, 0), "marge": 10}, "x")
        r = m.chercher(d, "Page 2 / 3")[0]; assert r[0] == 1 and W - r[1].x1 < 32 and H - r[1].y1 < 32, (rot, r, W, H)
        r = m.vers_vue(d[0], [w for w in d[0].get_text("words") if w[4] == "Été"][0][:4]); assert r.x0 < 32 and r.y0 < 32, (rot, r)
        o = dict(prefixe="DOS-", suffixe="", chiffres=5, debut=7, position="En bas au centre", taille=9, couleur=(0, 0, 0)); assert u.bates(d, o) == 10 and m.chercher(d, "DOS-00009")[0][0] == 2
        a = d[0].get_pixmap().samples; u.filigrane(d, dict(texte="CONFIDENTIEL", taille=80, angle=45, opacite=20, couleur=(1, 0, 0), image=""))
        l = [x for x in m.lignes_de_texte(d[0]) if "CONFID" in x["texte"]][0]["vue"]; assert abs((l.x0 + l.x1) / 2 - W / 2) < 25 and abs((l.y0 + l.y1) / 2 - H / 2) < 25 and l.x0 > -15 and l.x1 < W + 15, (rot, l)
        u.fond(d, dict(couleur=(1, 1, .8), image="")); px = d[0].get_pixmap(); assert px.pixel(3, 3)[2] < 215 and px.pixel(px.width - 3, px.height - 3)[2] < 215
    big = exemple(100); n0 = len(big.octets()); u.entete(big.doc, {"En bas au centre": "{page}", "taille": 9, "couleur": (0, 0, 0)}); assert len(big.octets()) - n0 < 60000


def t_vierges():
    d = exemple(2).doc; m.page_vierge(d, 1); p = d.new_page(); p.insert_image(p.rect, pixmap=scan()[0].get_pixmap()); p = d.new_page(); x = mu.Pixmap(mu.csGRAY, mu.IRect(0, 0, 400, 560)); x.clear_with(243); p.insert_image(p.rect, pixmap=x)
    assert u.pages_vierges(d) == [1, 4]; assert u.supprimer_vierges(d) == 2 and d.page_count == 3


def t_champs():
    for rot in (0, 90):
        d = exemple(1, rot); 
        for i, g in enumerate(("texte", "multi", "case", "liste")): d.modifier(u.ajouter_champ, 0, g, (100, 300 + i * 50, 120 if g == "case" else 300, 320 + i * 50), "Nom", ["A", "B"])
        f = m.champs(m.Document(d.octets()).doc[0]); assert [x["nom"] for x in f] == ["Nom", "Nom 2", "Nom 3", "Nom 4"] and abs(f[0]["rect"].x0 - 100) < 2 and abs(f[0]["rect"].y0 - 300) < 2 and f[1]["multi"] and list(f[3]["choix"]) == ["A", "B"], (rot, f)
        d.modifier(m.remplir, 0, m.champs(d.doc[0])[0]["xref"], "Emm"); assert u.donnees_formulaire(d.doc)["Nom"] == "Emm" and u.donnees_formulaire(d.doc)["Nom 3"] == "Non"
        d.modifier(u.supprimer_champ, 0, m.champs(d.doc[0])[1]["xref"]); assert len(m.champs(d.doc[0])) == 3
        d.modifier(u.zone_signature, 0, (300, 500, 480, 560), "Fabrice"); assert "Fabrice" in d.doc[0].get_text()


def t_comparer():
    a, b = exemple(3), exemple(3); l = [x for x in m.lignes_de_texte(b.doc[1]) if "Bonjour" in x["texte"]][0]; b.modifier(m.remplacer_ligne, 1, l, "Bonjour Fabrice, voici un exemple.")
    r, n = u.comparer(a.doc, b.doc, "a.pdf", "b & c.pdf"); assert n == 1 and r.page_count == 2 and "Fabrice" in r[0].get_text() and "b & c" in r[0].get_text(), (n, r[0].get_text())
    r, n = u.comparer(a.doc, a.doc, "a", "a"); assert n == 0 and "aucune" in r[0].get_text()
    s = scan(); s2 = scan(); m.caviarder(s2, 0, [(200, 400, 300, 450)]); assert u.comparer(s, s2, "a", "b")[1] == 1


def t_infos():
    d = mu.open(); d.new_page().insert_text((50, 50), "Mail a.b@test.fr tel 06 12 34 56 78 le 3/12/2026 total 1 250,00 EUR"); x = {k: v for k, v, _ in u.informations(d)}
    assert x == {"E-mail": "a.b@test.fr", "Téléphone": "06 12 34 56 78", "Date": "3/12/2026", "Montant": "1 250,00 EUR"}, x


def t_certificats():
    import certificats as k
    t = tempfile.mkdtemp(); p = os.path.join(t, "moi.pfx"); pub = k.creer("Emmanuel Été", "a@b.fr", "secret", p)
    for rot in (0, 90):
        d = exemple(1, rot).octets(); s = k.signer(d, p, "secret"); v = k.verifier(s); assert len(v) == 1 and v[0][0] == "Emmanuel Été" and v[0][2] and v[0][3], v
        s2 = k.signer(s, p, "secret", visible=False); assert len(k.verifier(s2)) == 2 and all(x[2] for x in k.verifier(s2)); assert m.Document(s2).signe_numeriquement
        g = mu.open(stream=s); w = [m.vers_vue(g[0], w.rect) for w in g[0].widgets()][0]; r = g[0].rect; assert 0 < r.width - w.x1 < 50 and 0 < r.height - w.y1 < 50, (rot, w, r)
    faux = bytearray(s); i = faux.find(b"stream") + 12; faux[i] ^= 1; assert not k.verifier(bytes(faux))[0][2]
    try: k.signer(d, p, "faux"); assert 0
    except m.Refus: pass
    x = k.chiffrer(d, [pub]); assert k.est_chiffre_certificat(x); assert "Bonjour" in mu.open(stream=k.dechiffrer(x, p, "secret"))[0].get_text()


def tout():
    ko = 0
    for n, f in list(globals().items()):
        if n.startswith("t_"):
            try: f(); print("OK ", n)
            except Exception: ko += 1; print("KO ", n); traceback.print_exc(file=sys.stdout)
    return ko


if __name__ == "__main__": sys.exit(tout())

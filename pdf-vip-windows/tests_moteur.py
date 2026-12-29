"""Vérifie chaque opération du moteur sur de vrais PDF. Lancé ici et sur Windows."""
import io, os, sys, tempfile
import pymupdf as mu
import moteur as m


def exemple(pages=4, rot=0):
    d = mu.open()
    for i in range(pages):
        p = d.new_page()
        p.insert_text((72, 100), f"Titre de la page {i + 1}", fontsize=20, fontname="hebo")
        p.insert_text((72, 130), "Bonjour Emmanuel, voici un exemple.", fontsize=12)
        p.insert_text((72, 144), "Deuxième ligne juste en dessous.", fontsize=12, color=(0, 0, 1))
        p.draw_rect((60, 60, 500, 200))
        if rot: p.set_rotation(rot)
    return m.Document(d.tobytes())


def image(w=1600, h=1200):
    import random
    random.seed(1)
    px = mu.Pixmap(mu.csRGB, mu.IRect(0, 0, w, h)); px.clear_with(200)
    for i in range(400):
        x, y = random.randrange(w - 90), random.randrange(h - 90)
        px.set_rect(mu.IRect(x, y, x + 80, y + 80), (random.randrange(256), random.randrange(256), random.randrange(256)))
    return px.tobytes("png")


def t_modifier_texte():
    for rot in (0, 90, 180, 270):
        d = exemple(1, rot)
        l = [x for x in m.lignes_de_texte(d.doc[0]) if "Bonjour" in x["texte"]][0]
        d.modifier(m.remplacer_ligne, 0, l, "Écrit à l’œil : 25 € — ça marche")
        t = d.doc[0].get_text()
        assert "25 €" in t and "Bonjour" not in t and "Deuxième ligne" in t and "Titre" in t, (rot, t)
        n = [x for x in m.lignes_de_texte(d.doc[0]) if "25 €" in x["texte"]][0]
        assert abs(n["origine"].x - l["origine"].x) < 1 and abs(n["origine"].y - l["origine"].y) < 1, (rot, l, n)
        assert all(abs(a - b) < .01 for a, b in zip(n["dir"], l["dir"])), (rot, l["dir"], n["dir"])
        assert len(d.doc[0].get_drawings()) == 1
        d.annuler(); assert "Bonjour" in d.doc[0].get_text()
        d.retablir(); assert "25 €" in d.doc[0].get_text()


def t_ajouter():
    d = exemple(1)
    d.modifier(m.ajouter_texte, 0, (100, 300), "Ligne A\nLigne B", 14, (1, 0, 0))
    d.modifier(m.placer_image, 0, (100, 400, 300, 550), image())
    assert "Ligne B" in d.doc[0].get_text()
    r, _ = m.images_de_page(d.doc[0])[0]
    d.modifier(m.remplacer_image, 0, r, image(300, 300)); assert len(m.images_de_page(d.doc[0])) == 1
    r, _ = m.images_de_page(d.doc[0])[0]
    d.modifier(m.supprimer_image, 0, r); assert not m.images_de_page(d.doc[0])
    assert "Ligne B" in d.doc[0].get_text()


def t_pages():
    d = exemple(4)
    titres = lambda: [p.get_text().split("\n")[0][-1:] for p in d.doc]
    d.modifier(m.deplacer_pages, [0, 2], 4); assert titres() == list("2413"), titres()
    d.modifier(m.deplacer_pages, [3], 0); assert titres() == list("3241"), titres()
    d.modifier(m.dupliquer, [0, 3]); assert titres() == list("332411"), titres()
    d.modifier(m.supprimer_pages, [0, 5]); assert titres() == list("3241")
    d.modifier(m.page_vierge, 1, 0); assert d.doc.page_count == 5 and not d.doc[1].get_text()
    d.modifier(m.inserer, 5, exemple(1).doc); assert d.doc.page_count == 6 and titres()[-1] == "1"
    d.modifier(m.tourner, [0], 90); assert d.doc[0].rotation == 90
    try: d.modifier(m.supprimer_pages, range(6)); assert 0
    except m.Refus: pass
    assert d.doc.page_count == 6


def t_recadrer():
    for rot in (0, 90):
        d = exemple(1, rot); r = d.doc[0].rect
        d.modifier(m.recadrer, [0], (50, 40, 30, 20))
        r2 = d.doc[0].rect
        assert abs(r.width - r2.width - 80) < .1 and abs(r.height - r2.height - 60) < .1
        d.modifier(m.recadrer, [0], (5, 5, 5, 5)); assert abs(r2.width - d.doc[0].rect.width - 10) < .1
        if True:
            l = [x for x in m.lignes_de_texte(d.doc[0]) if "Bonjour" in x["texte"]][0]
            assert rot or abs(l["origine"].x - 17) < 1, l["origine"]
            d.modifier(m.remplacer_ligne, 0, l, "Après recadrage")
            n = [x for x in m.lignes_de_texte(d.doc[0]) if "Après" in x["texte"]][0]
            assert abs(n["origine"].y - l["origine"].y) < 1, (l["origine"], n["origine"])
            d.modifier(m.annoter, 0, "rectangle", (20, 20, 60, 60))
            a = m.commentaires(d.doc)[0]["rect"]; assert abs(a.x0 - 20) < 4 and abs(a.y0 - 20) < 4, a
        d.modifier(m.annuler_recadrage, [0]); assert abs(d.doc[0].rect.width - r.width) < .1


def t_fusion_division():
    f = m.fusionner([exemple(2).doc, exemple(3).doc]); assert f.page_count == 5
    assert m.analyser_plages("1-2, 4, 5-", 6) == [[0, 1], [3], [4, 5]]
    for mauvais in ("9", "abc", "", "3-1"):
        try: m.analyser_plages(mauvais, 6); assert 0, mauvais
        except m.Refus: pass
    with tempfile.TemporaryDirectory() as t:
        s = m.diviser(f, [[0, 1], [2]], t, "Doc"); s += m.diviser(f, [[2]], t, "Doc")
        assert len(set(s)) == 3 and mu.open(s[0]).page_count == 2


def t_compression():
    d = exemple(1); d.modifier(m.placer_image, 0, (100, 300, 400, 525), image(2400, 1800))
    avant = len(d.octets()); tailles = [len(m.compresser(d, n)) for n in m.NIVEAUX]
    # à contenu égal, la taille varie de quelques octets (identifiant du PDF)
    assert tailles[2] <= tailles[1] <= tailles[0] + 32 and max(tailles) <= avant and tailles[2] < avant * .8, (avant, tailles)
    assert "Bonjour" in mu.open(stream=m.compresser(d, list(m.NIVEAUX)[2])).load_page(0).get_text()
    print("   ", avant, tailles)


def t_protection():
    d = exemple(1); perm = mu.PDF_PERM_ACCESSIBILITY | mu.PDF_PERM_PRINT
    with tempfile.TemporaryDirectory() as t:
        c = os.path.join(t, "é secret.pdf")
        d.protection = dict(user="abc", owner="maitre", perm=perm); d.enregistrer(c)
        for pw in (None, "faux"):
            try: m.Document.ouvrir(c, pw); assert 0
            except m.MotDePasse: pass
        u = m.Document.ouvrir(c, "abc"); assert u.lecture_seule
        try: u.modifier(m.tourner, [0], 90); assert 0
        except m.Refus: pass
        o = m.Document.ouvrir(c, "maitre"); assert not o.lecture_seule
        o.protection = None; o.enregistrer(c); assert not m.Document.ouvrir(c).protection
        # droits seulement, sans mot de passe d'ouverture
        d.protection = dict(user="", owner="maitre", perm=perm); d.enregistrer(c)
        x = m.Document.ouvrir(c); assert x.lecture_seule
        assert not m.Document.ouvrir(c, "maitre").lecture_seule
        # un PDF à mot de passe reste protégé quand on le modifie
        d.protection = dict(user="abc", owner="abc", perm=-4); d.enregistrer(c)
        y = m.Document.ouvrir(c, "abc"); y.modifier(m.tourner, [0], 90); y.enregistrer(c)
        z = mu.open(c); assert z.needs_pass and z.authenticate("abc") and "Bonjour" in z[0].get_text() and "Bonjour" in y.doc[0].get_text(); z.close()
        for pw in ("abc", "maitre"):      # le contenu doit être lisible quel que soit le mot de passe utilisé
            d.protection = dict(user="abc", owner="maitre", perm=perm); d.enregistrer(c); assert "Bonjour" in m.Document.ouvrir(c, pw).doc[0].get_text()


def t_caviarder():
    d = exemple(1); d.modifier(m.placer_image, 0, (100, 300, 400, 525), image())
    d.modifier(m.caviarder, 0, [(70, 118, 300, 129)])
    b = d.octets(); assert "Bonjour" not in mu.open(stream=b)[0].get_text() and "Deuxième" in mu.open(stream=b)[0].get_text()
    px = d.doc[0].get_pixmap(); assert px.pixel(150, 125) == (0, 0, 0)


def t_commentaires():
    d = exemple(1); r, t = m.mots_entre(d.doc[0], (75, 126), (300, 141))
    assert len(r) == 2 and t.startswith("Bonjour"), (r, t)
    for g in ("surligner", "souligner", "barrer"): d.modifier(m.annoter, 0, g, r)
    d.modifier(m.annoter, 0, "note", (400, 80), texte="À revoir", auteur="Emmanuel")
    d.modifier(m.annoter, 0, "encre", [[(100, 300), (150, 350), (200, 300)]])
    for g in ("rectangle", "ellipse"): d.modifier(m.annoter, 0, g, (100, 400, 200, 450))
    for g in ("trait", "fleche"): d.modifier(m.annoter, 0, g, ((250, 400), (350, 450)))
    d.modifier(m.annoter, 0, "zone", (100, 500, 300, 540), texte="Été à 5 €")
    c = m.commentaires(d.doc); assert len(c) == 10, len(c)
    n = [x for x in c if x["genre"] == "Note"][0]; assert n["auteur"] == "Emmanuel"
    d.modifier(m.modifier_annot, 0, n["xref"], "Corrigé"); assert "Corrigé" in [x["texte"] for x in m.commentaires(d.doc)]
    d.modifier(m.modifier_annot, 0, n["xref"], supprimer=True); assert len(m.commentaires(d.doc)) == 9


def formulaire():
    d = mu.open(); p = d.new_page()
    p.insert_text((72, 60), "Formulaire", fontsize=18)
    for i, (typ, nom) in enumerate([(mu.PDF_WIDGET_TYPE_TEXT, "nom"), (mu.PDF_WIDGET_TYPE_CHECKBOX, "ok"), (mu.PDF_WIDGET_TYPE_COMBOBOX, "ville")]):
        w = mu.Widget(); w.field_type, w.field_name = typ, nom
        w.rect = mu.Rect(150, 90 + 40 * i, 170 if nom == "ok" else 350, 110 + 40 * i)
        w.border_color = (.5, .5, .5)
        if nom == "ville": w.choice_values = ["Nice", "Marseille"]
        p.insert_text((72, 105 + 40 * i), nom); p.add_widget(w)
    return m.Document(d.tobytes())


def t_formulaire():
    d = formulaire(); c = {x["nom"]: x for x in m.champs(d.doc[0])}
    d.modifier(m.remplir, 0, c["nom"]["xref"], "Emmanuel é"); d.modifier(m.remplir, 0, c["ok"]["xref"], True)
    d.modifier(m.remplir, 0, c["ville"]["xref"], "Nice")
    v = {x["nom"]: x["valeur"] for x in m.champs(m.Document(d.octets()).doc[0])}
    assert v["nom"] == "Emmanuel é" and v["ok"] not in ("Off", False, "") and v["ville"] == "Nice", v
    d.modifier(m.aplatir); assert not m.champs(d.doc[0]) and "Emmanuel" in d.doc[0].get_text()


def t_divers():
    d = exemple(2); assert "Bonjour" in m.texte_complet(d.doc) and len(m.chercher(d.doc, "bonjour")) == 2
    d.doc.set_metadata({"author": "Moi"}); d.modifier(m.nettoyer_infos); assert not d.doc.metadata["author"]
    with tempfile.TemporaryDirectory() as t:
        c = os.path.join(t, "a.png"); open(c, "wb").write(image(200, 100)); assert m.Document.ouvrir(c).doc.page_count == 1
        c = os.path.join(t, "b.pdf"); open(c, "wb").write(b"rien")
        try: m.Document.ouvrir(c); assert 0
        except m.Refus: pass


def t_pages_tournees():
    """Tout doit tomber au même endroit à l'écran, quelle que soit la rotation ou le recadrage."""
    from io import BytesIO
    for rot in (0, 90, 180, 270):
        for crop in (None, (30, 20, 560, 700)):
            d0 = exemple(1).doc
            if crop: d0[0].set_cropbox(crop)
            d0[0].set_rotation(rot)
            d = m.Document(d0.tobytes()); pg = lambda: d.doc[0]
            noir = lambda x, y: sum(pg().get_pixmap().pixel(int(x), int(y))) < 200
            im = mu.Pixmap(mu.csRGB, mu.IRect(0, 0, 100, 50)); im.clear_with(255); im.set_rect(mu.IRect(0, 0, 50, 50), (0, 0, 0))
            d.modifier(m.placer_image, 0, (300, 300, 400, 350), im.tobytes("png"))
            assert noir(310, 325) and noir(345, 325) and not noir(360, 325), ("image", rot, crop)
            assert abs(m.images_de_page(pg())[0][0].x0 - 300) < 1
            d.modifier(m.ajouter_texte, 0, (300, 400), "HAUTGAUCHE", 14)
            l = [x for x in m.lignes_de_texte(pg()) if x["texte"] == "HAUTGAUCHE"][0]
            assert abs(l["vue"].x0 - 300) < 2 and 395 < l["vue"].y0 < 405 and l["vue"].width > l["vue"].height, ("texte", rot, crop, l["vue"])
            d.modifier(m.remplacer_ligne, 0, l, "DECALE", decalage=(20, 30))
            l2 = [x for x in m.lignes_de_texte(pg()) if x["texte"] == "DECALE"][0]
            assert abs(l2["vue"].x0 - 320) < 2 and abs(l2["vue"].y0 - l["vue"].y0 - 30) < 2, ("décalage", rot, crop, l2["vue"])
            d.modifier(m.annoter, 0, "rectangle", (200, 200, 260, 230), couleur=(0, 0, 0))
            assert noir(200, 215) and noir(230, 200), ("rectangle", rot, crop)
            a = m.commentaires(d.doc)[0]["rect"]; assert abs(a.x0 - 200) < 4 and abs(a.y1 - 230) < 4, (rot, crop, a)
            d.modifier(m.annoter, 0, "zone", (200, 250, 290, 280), texte="Zone")
            r, t = m.mots_entre(pg(), (l2["vue"].x0 + 2, l2["vue"].y0 + 5), (l2["vue"].x1 - 2, l2["vue"].y1 - 3))
            assert t == "DECALE" and abs(r[0].x0 - 320) < 2, (rot, crop, r, t)
            assert abs(m.chercher(d.doc, "DECALE")[0][1].x0 - 320) < 2
            d.modifier(m.caviarder, 0, [(315, 425, 420, 450)]); assert noir(400, 440) and "DECALE" not in pg().get_text()
            avant = pg().get_pixmap(clip=mu.Rect(100, 90, 350, 330)).samples
            d.modifier(m.recadrer, [0], (100, 90, 20, 10)); apres = pg().get_pixmap(clip=mu.Rect(0, 0, 250, 240)).samples
            assert sum(abs(a - b) > 60 for a, b in zip(avant, apres)) < 600, ("recadrage", rot, crop)


def tout():
    import traceback
    ko = 0
    for k, f in list(globals().items()):
        if k.startswith("t_"):
            try: f(); print("OK ", k)
            except Exception: ko += 1; print("KO ", k); traceback.print_exc(file=sys.stdout)
    return ko


if __name__ == "__main__":
    sys.exit(tout())

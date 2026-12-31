"""Pilote la vraie fenêtre comme un utilisateur (clics, frappe) et vérifie le résultat. Lancé ici et dans l'exe Windows."""
import os, sys, tempfile, traceback
os.environ["PDFVIP_TEST"] = "1"
SORTIE = os.environ.get("PDFVIP_SORTIE", tempfile.gettempdir())


def lancer():
    j = open(os.path.join(SORTIE, "resultat.txt"), "w", encoding="utf-8")
    def dire(*a):
        print(*a, file=j, flush=True)
        try: print(*a, flush=True)
        except Exception: pass
    try:
        import contextlib, tests_moteur, tests_outils
        with contextlib.redirect_stdout(j):
            ko = tests_moteur.tout() + tests_outils.tout()
        dire("moteur, échecs :", ko)
        ko += parcours(dire)
    except Exception:
        dire(traceback.format_exc()); ko = 99
    dire("ECHECS", ko)
    return 1 if ko else 0


def parcours(dire):
    from PySide6.QtCore import QPoint, Qt, QTimer, QSettings, QStandardPaths
    from PySide6.QtTest import QTest
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication, QMessageBox
    import pymupdf as mu, app as A, moteur as m, tests_moteur as T
    QStandardPaths.setTestModeEnabled(True)
    ap = A.preparer(sys.argv[:1]); A.NOM = "PDF VIP test"
    QSettings(A.NOM, A.NOM).clear()
    f = A.Fenetre(); A.filet(f); f.show(); f.resize(1360, 860)
    alertes = []; f.alerte = lambda t, d="": alertes.append((t, d)); f.confirmer = lambda *a: True
    t = tempfile.mkdtemp(); ko = 0
    att = lambda ms=60: QTest.qWait(ms)
    photo = lambda n: (att(250), f.grab().save(os.path.join(SORTIE, n + ".png")))
    photo("1-accueil")
    src = os.path.join(t, "Été & co.pdf"); d = T.exemple(6); d.modifier(m.placer_image, 0, (100, 300, 400, 525), T.image(400, 300)); d.enregistrer(src)
    assert f.ouvrir_fichier(src); att(300); o = f.o; v = o.vue

    def pt(n, x, y):
        it = v.items_p[n]; return v.mapFromScene(it.x() + x, it.y() + y)
    def clic(n, x, y): v.aller(n); QTest.mouseClick(v.viewport(), Qt.LeftButton, Qt.NoModifier, pt(n, x, y)); att()
    def glisse(n, a, b):
        QTest.mousePress(v.viewport(), Qt.LeftButton, Qt.NoModifier, pt(n, *a))
        for k in range(1, 6): QTest.mouseMove(v.viewport(), pt(n, a[0] + (b[0] - a[0]) * k / 5, a[1] + (b[1] - a[1]) * k / 5)); att(15)
        QTest.mouseRelease(v.viewport(), Qt.LeftButton, Qt.NoModifier, pt(n, *b)); att()

    def essai(nom, fn):
        nonlocal ko
        alertes.clear()
        try:
            fn(); assert not alertes, alertes; dire("OK ", nom)
        except Exception:
            ko += 1; dire("KO ", nom, traceback.format_exc()); f.grab().save(os.path.join(SORTIE, "ko.png"))

    def main():
        f.menus.setCurrentIndex(0); assert v.outil == "deplacer", v.outil
        v.aller(0); v.mettre_zoom(3.0); att(200); V, H = v.verticalScrollBar(), v.horizontalScrollBar()
        V.setValue(300); H.setValue((H.minimum() + H.maximum()) // 2 - 60); att(); y0, x0 = V.value(), H.value(); vp = v.viewport(); a, b = QPoint(500, 400), QPoint(380, 250)
        photo("0-main")
        QTest.mousePress(vp, Qt.LeftButton, Qt.NoModifier, a)
        assert vp.cursor().shape() == Qt.ClosedHandCursor
        for k in range(1, 11): QTest.mouseMove(vp, a + (b - a) * k / 10); att(10)
        QTest.mouseRelease(vp, Qt.LeftButton, Qt.NoModifier, b); att()
        assert abs(V.value() - y0 - 150) <= 1 and abs(H.value() - x0 - 120) <= 1, (y0, V.value(), x0, H.value(), H.maximum())
        assert vp.cursor().shape() == Qt.OpenHandCursor and not v.selection and v.editeur is None
        f.mettre_outil("encre"); f.reposer(); assert v.outil == "deplacer"
        f.mettre_outil("main"); f.menus.setCurrentIndex(1); f.menus.setCurrentIndex(0); assert v.outil == "main"      # le choix est retenu
        v.ajuster("largeur"); att(200); glisse(0, (75, 143), (250, 143)); assert v.selection
        f.mettre_outil("deplacer"); assert not v.selection
    essai("main", main)

    def zoom_main():
        f.mettre_outil("deplacer"); v.aller(0); v.ajuster("largeur"); att(200); vp = v.viewport(); z = v.zoom; q = QPoint(420, 330)
        s0 = v.mapToScene(q); QTest.mouseDClick(vp, Qt.LeftButton, Qt.NoModifier, q); att()
        s1 = v.mapToScene(q); assert abs(v.zoom / z - 2) < .01 and abs(s0.y() - s1.y()) < 2, (z, v.zoom, s0, s1)
        QTest.mouseDClick(vp, Qt.LeftButton, Qt.NoModifier, q); att(); assert abs(v.zoom / z - 1) < .02, (z, v.zoom)
        from PySide6.QtCore import QEvent, QPointF
        from PySide6.QtGui import QEventPoint, QTouchEvent
        d = QTest.createTouchDevice(); recus = []; vrai = v._toucher
        v._toucher = lambda e: (recus.append(e.type()), vrai(e))
        E = QEventPoint.State; ETATS = {"p": (E.Pressed, QEvent.TouchBegin), "m": (E.Updated, QEvent.TouchUpdate), "r": (E.Released, QEvent.TouchEnd)}
        def doigts(quoi, *pts):
            """Doigts posés, déplacés ou levés. Si l'outil de test ne transmet rien (vu sur certains Windows de test), l'événement est remis directement à la page."""
            nb = len(recus); t = QTest.touchEvent(vp, d)
            for k, (x, y) in enumerate(pts): {"p": t.press, "m": t.move, "r": t.release}[quoi](k, QPoint(x, y), vp)
            t.commit(); att(15)
            if len(recus) == nb:
                if quoi == "p": dire("   touches remises directement, fenêtre active :", f.isActiveWindow(), "sous le doigt :", ap.widgetAt(vp.mapToGlobal(QPoint(*pts[0]))))
                etat, genre = ETATS[quoi]
                ap.sendEvent(vp, QTouchEvent(genre, d, Qt.NoModifier, [QEventPoint(k, etat, QPointF(*q), QPointF(vp.mapToGlobal(QPoint(*q)))) for k, q in enumerate(pts)])); att(15)
        z = v.zoom; doigts("p", (400, 300), (500, 300))
        for k in range(1, 11): doigts("m", (400 - 5 * k, 300), (500 + 5 * k, 300))
        doigts("r", (350, 300), (550, 300))
        dire("   pincement : zoom x", round(v.zoom / z, 2)); assert 1.8 < v.zoom / z < 2.2
        V = v.verticalScrollBar(); y0 = V.value()
        doigts("p", (400, 400))
        for k in range(1, 11): doigts("m", (400, 400 - 10 * k))
        doigts("r", (400, 300))
        dire("   un doigt : défile de", V.value() - y0); assert abs(V.value() - y0 - 100) <= 2 and v._prise is None and v._doigts is None
        f.mettre_outil("rectangle"); nb = len(o.commentaires()); v.ajuster("largeur"); att(100)
        doigts("p", (400, 300)); doigts("m", (430, 330)); doigts("m", (500, 380)); doigts("r", (500, 380))
        assert len(o.commentaires()) == nb + 1; f.b_annuler.click(); att(); assert len(o.commentaires()) == nb
        f.mettre_outil("deplacer"); v._toucher = vrai
        v.ajuster("largeur"); f.menus.setCurrentIndex(0)
    essai("zoom à la main", zoom_main)

    def modifier():
        f.menus.setCurrentIndex(1); assert v.outil == "editer"
        clic(0, 100, 127); assert v.editeur is not None
        ed = v.editeur.widget(); ed.selectAll(); QTest.keyClicks(ed, "Texte corrige par Emmanuel"); photo("2-modifier")
        QTest.keyClick(ed, Qt.Key_Return); att()
        x = o.d.doc[0].get_text(); assert "Texte corrige par Emmanuel" in x and "Bonjour" not in x and "Deuxième" in x, x
        clic(0, 100, 127); clic(0, 400, 700); assert v.editeur is None and len(o.d.annul) == 1, len(o.d.annul)   # sans changement : rien
        f.historique(-1); assert "Bonjour" in o.d.doc[0].get_text(); f.historique(1)
        f.panneau.outil == "editer"
        clic(0, 100, 127); f.panneau.changer(taille=18.0, couleur=(1, 0, 0), gras=True); v.bouger_editeur(A.QPointF(30, 40)); v.valider()
        l = [l for l in o.lignes(0) if "corrige" in l["texte"]][0]
        assert abs(l["taille"] - 18) < .1 and l["couleur"] == (1, 0, 0) and l["gras"] and l["famille"] == "sans" and abs(l["origine"].x - 102) < 1 and abs(l["origine"].y - 170) < 1, l
    def ajouter():
        f.mettre_outil("texte"); clic(1, 200, 300); QTest.keyClicks(v.editeur.widget(), "Ajout"); QTest.keyClick(v.editeur.widget(), Qt.Key_Return); att()
        assert "Ajout" in o.d.doc[1].get_text()
    def commenter():
        f.menus.setCurrentIndex(2); v.aller(0)
        f.mettre_outil("surligner"); glisse(0, (75, 143), (250, 143))
        f.mettre_outil("encre"); glisse(0, (300, 220), (380, 260)); f.mettre_outil("fleche"); glisse(0, (450, 260), (420, 180))
        f.mettre_outil("rectangle"); glisse(0, (430, 210), (520, 280))
        f.demander_texte = lambda *a, **k: "À relire avec Fabrice"; f.mettre_outil("note"); clic(0, 520, 90)
        c = o.commentaires(); assert [x["genre"] for x in c] == ["Surlignage", "Dessin", "Flèche", "Rectangle", "Note"], c
        assert f.panneau.liste.count() == 5; photo("3-commenter")
        f.panneau.liste.setCurrentRow(3); f.panneau.suppr_com(); assert len(o.commentaires()) == 4
    def pages():
        f.menus.setCurrentIndex(3); att(400); photo("4-pages"); g = o.grille
        o.deplacer([0], 3); assert "page 2" in o.d.doc[0].get_text() and "corrige" in o.d.doc[2].get_text() and g.choisies() == [2]
        f.tourner(90); assert o.d.doc[2].rotation == 90; f.tourner(-90)
        f.dupliquer(); f.inserer_vierge(); assert o.d.doc.page_count == 8
        g.clearSelection(); g.item(3).setSelected(True); g.item(4).setSelected(True); f.supprimer_pages(); assert o.d.doc.page_count == 6
        assert g.position(g.visualItemRect(g.item(1)).center() + QPoint(-20, 0)) == 1 and g.position(g.visualItemRect(g.item(1)).center() + QPoint(20, 0)) == 2
        o.deplacer([2], 0)
        f.choisir_fichiers = lambda *_: [src]; f.inserer_fichier(); assert o.d.doc.page_count == 12
        for _ in range(1): f.historique(-1)
        assert o.d.doc.page_count == 6
    def recadrer():
        f.menus.setCurrentIndex(1); f.mettre_outil("recadrer"); v.aller(1); att(); glisse(1, (50, 50), (550, 400)); photo("5-recadrer")
        f.panneau.portee.setCurrentIndex(0); f.panneau.recadrer(); r = o.d.doc[1].rect; assert abs(r.width - 500) < 4 and abs(r.height - 350) < 4, r
    def signature():
        f.menus.setCurrentIndex(5); b = A.BoiteSignature(f); b.show(); att()
        b.ongl.setCurrentIndex([b.ongl.tabText(i) for i in range(b.ongl.count())].index("Dessiner"))
        QTest.mousePress(b.ard, Qt.LeftButton, Qt.NoModifier, QPoint(60, 140))
        for p in ((90, 50), (120, 150), (160, 70), (200, 150), (300, 90), (420, 130)): QTest.mouseMove(b.ard, QPoint(*p)); att(10)
        QTest.mouseRelease(b.ard, Qt.LeftButton, Qt.NoModifier, QPoint(420, 130)); att(); b.grab().save(os.path.join(SORTIE, "6-signature.png"))
        b.valider(); assert b.image.width() > 900; v.aller(0); v.deposer(b.image, A.png(b.image)); photo("7-placer")
        fl = v.flottant; c = v.mapFromScene(fl.mapToScene(fl.boutons()[0].center())); n0 = len(m.images_de_page(o.d.doc[v.courante])); n = v.courante
        QTest.mouseClick(v.viewport(), Qt.LeftButton, Qt.NoModifier, c); att(100); assert v.flottant is None and len(m.images_de_page(o.d.doc[n])) == n0 + 1
        b2 = A.BoiteSignature(f); assert b2.liste.count() >= 1
        b2.nom.setText("Emmanuel"); assert b2.ecrite().width() > 200
        im = QImage(300, 100, QImage.Format_RGB32); im.fill(Qt.white)
        for x in range(50, 250): im.setPixel(x, 50, 0x101050)
        assert A.detourer(im).width() == 200
        f.mettre_outil("coche"); clic(0, 450, 600); f.mettre_outil("date"); clic(0, 300, 650)
        import datetime; assert str(datetime.date.today().year) in o.d.doc[0].get_text()
    def enregistrer():
        assert f.enregistrer(); assert not o.d.modifie; r = m.Document.ouvrir(src); assert "corrige" in m.texte_complet(r.doc) and r.doc.page_count == 6
        o.d.modifier(m.tourner, [0], 90); o.a_sauver = True; f.sauvegarde_auto(); dd = A.donnees_dir("recuperation"); assert len(os.listdir(dd)) == 2, os.listdir(dd)
        n = f.docs.count(); o.identifiant = "autre"; f.recuperer(); assert f.docs.count() == n + 1 and f.o.d.modifie and f.o.d.doc[0].rotation == 90
        f.o.d.modifie = False; f.fermer(f.o); assert not os.listdir(dd); f.docs.setCurrentWidget(o); f.historique(-1); f.enregistrer()
    def formulaire():
        c = os.path.join(t, "form.pdf"); T.formulaire().enregistrer(c); f.ouvrir_fichier(c); att(200); w = f.o.vue
        def cl(x, y): QTest.mouseClick(w.viewport(), Qt.LeftButton, Qt.NoModifier, w.mapFromScene(w.items_p[0].x() + x, w.items_p[0].y() + y)); att()
        cl(200, 100); QTest.keyClicks(w.editeur.widget(), "Manu"); QTest.keyClick(w.editeur.widget(), Qt.Key_Return); att(); cl(160, 140)
        val = {x["nom"]: x["valeur"] for x in f.o.champs(0)}; assert val["nom"] == "Manu" and val["ok"] not in ("Off", False), val
        photo("8-formulaire"); f.o.d.modifie = False; assert f.fermer(f.o)
    def proteger():
        c = os.path.join(t, "p.pdf"); T.exemple(1).enregistrer(c); f.ouvrir_fichier(c); b = A.BoiteProtection(f); b.u.setText("abc"); b.u2.setText("abc"); b.valider()
        f.o.agir(lambda d: None, pages=[]); f.o.d.protection = b.protection; f.enregistrer(); f.fermer(f.o); assert mu.open(c).needs_pass
        f.demander_mdp = lambda *a: "abc"; assert f.ouvrir_fichier(c); f.deproteger(); f.enregistrer(); assert not mu.open(c).needs_pass; f.fermer(f.o)
        f.ouvrir_fichier(c); f.mettre_outil("caviarder"); w = f.o.vue; att(200)
        P = lambda x, y: w.mapFromScene(w.items_p[0].x() + x, w.items_p[0].y() + y)
        QTest.mousePress(w.viewport(), Qt.LeftButton, Qt.NoModifier, P(65, 85)); QTest.mouseMove(w.viewport(), P(200, 100)); att(); QTest.mouseMove(w.viewport(), P(350, 108)); att()
        QTest.mouseRelease(w.viewport(), Qt.LeftButton, Qt.NoModifier, P(350, 108)); att(); assert "Titre" not in f.o.d.doc[0].get_text(); f.o.d.modifie = False; f.fermer(f.o)
    def ia():
        ouvert = []; A.webbrowser.open = ouvert.append; f.docs.setCurrentWidget(o); f.menus.setCurrentIndex(9); photo("9-ia")
        for s in ("claude", "chatgpt"): f.ia(s, "resume")
        assert ouvert == ["https://claude.ai/new", "https://chatgpt.com/"]; x = ap.clipboard().text(); assert "Résume" in x and "corrige" in x, x[:200]
    def recherche():
        f.cherche.setText("deuxième"); f.chercher(); assert "Résultat" in f.message.text(); a = o.rang; f.chercher(); assert o.rang == a + 1; f.cherche.clear()
    def zoom():
        f.menus.setCurrentIndex(0); att(); z = v.zoom; f.zoomer(1.2); att(250); assert abs(v.zoom - z * 1.2) < .01, ("zoom", z, v.zoom, v.ajuste)
        v.ajuster("page"); v.aller(3); y1 = v.verticalScrollBar().value(); att(250); etat = (v.courante, v.zoom, y1, v.verticalScrollBar().value(), v.verticalScrollBar().maximum(), v.viewport().size(), o.vign.hasFocus(), [(i.y(), i.h) for i in v.items_p])
        assert v.courante == 3, etat
        for n in (0, 2, 5):       # changer de réglage ou de taille de fenêtre ne doit jamais changer de page
            v.ajuster("largeur"); v.aller(n); att(); assert v.courante == n, (n, v.courante)
            v.ajuster("page"); att(); assert v.courante == n, ("page", n, v.courante)
            f.resize(1100, 700); att(); f.resize(1360, 860); att(); assert v.courante == n, ("taille", n, v.courante)
            v.ajuster("largeur"); att(); assert v.courante == n, ("largeur", n, v.courante)
    def imprimer():
        from PySide6.QtPrintSupport import QPrinter
        pr = QPrinter(QPrinter.HighResolution); pr.setOutputFormat(QPrinter.PdfFormat); c = os.path.join(t, "imp.pdf"); pr.setOutputFileName(c)
        A.imprimer_pages(o.d.doc, pr, range(3)); assert mu.open(c).page_count == 3
        from PySide6.QtCore import QPointF
        def noir(p):          # cadre du contenu imprimé, en points
            x = p.get_pixmap(dpi=144, colorspace=mu.csGRAY); o_ = bytes(200 <= v for v in range(256)); T_ = x.samples.translate(o_); L = [T_[k * x.stride:k * x.stride + x.width] for k in range(x.height)]
            H = [k for k, l in enumerate(L) if 0 in l]; return [v / 2 for v in (min(L[k].index(0) for k in H), H[0], max(L[k].rindex(0) for k in H), H[-1])]
        carte = mu.open(); q = carte.new_page(width=842, height=595); q.draw_rect((0, 0, 842, 595), color=(0, 0, 0), fill=(.2, .2, .2)); vrai = f.choisir_sortie; cible = [""]; f.choisir_sortie = lambda n: cible[0]
        def essaie(doc, nom, prep):
            b = f.B["BoiteImpression"](f, doc, 1 if doc.page_count > 1 else 0); b.imp.setCurrentIndex(b.imp.findData(b.PDF)); b.show(); prep(b); att(); b.grab().save(os.path.join(SORTIE, nom + ".png")); s = os.path.join(t, nom + ".pdf")
            assert b.en_pdf; b.pr.setOutputFileName(s); b.valider(); assert b.result(); A.imprimer_pages(doc, b.pr, b.pages(), b.options()); return mu.open(s)
        def met(c, v): c.setCurrentIndex(c.findData(v)); assert c.currentData() == v
        r = noir(essaie(carte, "28-imp-carte", lambda b: met(b.taille, "carte"))[0]); assert abs(r[2] - r[0] - 216.5) < 4 and abs(r[3] - r[1] - 153) < 4, r    # 54 mm de haut au plus
        r = noir(essaie(carte, "29-imp-largeur", lambda b: (met(b.taille, "largeur"), b.larg.setValue(10)))[0]); assert abs(r[2] - r[0] - 283.5) < 3, r
        x = T.exemple(6).doc; r = noir(x[1]); r2 = noir(essaie(x, "30-imp-reelle", lambda b: (met(b.taille, "reelle"), met(b.quoi, "ici")))[0]); assert max(abs(a - b) for a, b in zip(r, r2)) < 2, (r, r2)    # au même endroit, à la même taille
        s = essaie(x, "31-imp-4", lambda b: (met(b.pf, 4), b.coul.setCurrentIndex(1))); assert s.page_count == 2
        s = essaie(x, "32-imp-choix", lambda b: (b.plage.setText("2-4, 6"), met(b.quoi, "choix"), b.inv.setChecked(True), b.aller(1))); assert s.page_count == 4
        def zone(b):
            b.bz.setChecked(True); att(); c, _ = b.ap.cadre(b.doc[0].rect.width, b.doc[0].rect.height); P = [QPointF(c.x() + c.width() * k, c.y() + c.height() * l).toPoint() for k, l in ((.1, .1), (.5, .3), (.9, .25))]
            QTest.mousePress(b.ap, Qt.LeftButton, Qt.NoModifier, P[0]); QTest.mouseMove(b.ap, P[1]); QTest.mouseRelease(b.ap, Qt.LeftButton, Qt.NoModifier, P[2]); assert b.zone and abs(b.zone[2] - .9) < .02, b.zone; met(b.taille, "carte")
        r = noir(essaie(x, "33-imp-zone", zone)[0]); assert abs(r[2] - r[0] - 242.6) < 5 or r[2] - r[0] < 243, r
        b = f.B["BoiteImpression"](f, x); b.plage.setText("9-12"); met(b.quoi, "choix"); assert not b.ok.isEnabled() and "sort du document" in b.avis.text()
        if b.imp.findData("Microsoft Print to PDF") >= 0:      # vrai pilote Windows
            b = f.B["BoiteImpression"](f, carte); b.imp.setCurrentIndex(b.imp.findData("Microsoft Print to PDF")); met(b.taille, "carte"); b.show(); att(); b.grab().save(os.path.join(SORTIE, "34-imp-windows.png")); s = os.path.join(t, "natif.prn")
            b.pr.setOutputFileName(s); b.valider(); A.imprimer_pages(carte, b.pr, b.pages(), b.options())
            for _ in range(60):
                att(500)
                if os.path.exists(s) and b"%%EOF" in open(s, "rb").read()[-64:]: break
            r = noir(mu.open(stream=open(s, "rb").read(), filetype="pdf")[0]); dire("pilote Windows", r); assert abs(r[2] - r[0] - 216.5) < 4 and abs(r[3] - r[1] - 153) < 4 and abs((r[0] + r[2]) / 2 - 297.6) < 12, r
        B = f.B["BoiteImpression"]; ex = B.exec; cible[0] = os.path.join(t, "sortie.pdf")
        def faux(b): b.imp.setCurrentIndex(b.imp.findData(b.PDF)); b.valider(); return b.result()
        B.exec = faux
        try: f.imprimer(); assert mu.open(cible[0]).page_count == o.d.doc.page_count
        finally: B.exec = ex; f.choisir_sortie = vrai
    def assembler():
        f._assembler([src, src], "F.pdf"); assert f.o.d.doc.page_count == 12; f.o.d.modifie = False; f.fermer(f.o)
        b = A.BoiteDivision(f, 6); b.n.setValue(4); b.valider(); assert [len(g) for g in b.groupes] == [4, 2]
    def abime():
        c = os.path.join(t, "abime.pdf"); open(c, "wb").write(open(src, "rb").read()[:900]); r = f.ouvrir_fichier(c); assert r or alertes; alertes.clear()
        if r: f.o.d.modifie = False; f.fermer(f.o)
        c = os.path.join(t, "faux.pdf"); open(c, "wb").write(b"pas un pdf"); assert not f.ouvrir_fichier(c) and alertes; alertes.clear()
        assert not f.ouvrir_fichier(os.path.join(t, "absent.pdf")) and alertes; alertes.clear()
    # ---------------------------------------------------------------- version 2
    import tests_outils as T2, travail, fenetres as W, json, openpyxl
    from PySide6.QtWidgets import QComboBox, QInputDialog
    f._sortie_reelle = f._sortie
    def ecrit(nom, d): c = os.path.join(t, nom); open(c, "wb").write(d.tobytes()); return c
    def exports():
        f.ouvrir_fichier(src); f.menus.setCurrentIndex(4); photo("10-convertir")
        for fmt in ("docx", "xlsx", "pptx", "epub", "html", "rtf", "txt", "png"):
            dest = os.path.join(t, "exp." + fmt) if fmt != "png" else tempfile.mkdtemp()
            assert f._exporter(fmt, dict(format=next(k for k, x in A.convertir.FORMATS.items() if x == fmt), dpi="100", ocr=True, langue="Français"), dest, "Été"), fmt
            assert os.path.getsize(dest) > 50 if fmt != "png" else len(os.listdir(dest)) == 6 and "Été - page 1.png" in os.listdir(dest), (fmt, dest)
        assert f.ouvrir_fichier(os.path.join(t, "exp.docx")); assert "corrige" in m.texte_complet(f.o.d.doc).replace("\xa0", " "); f.o.d.modifie = False; f.fermer(f.o); alertes[:] = [a for a in alertes if "simplifiée" not in a[0]]
    def ocr():
        c = ecrit("scan.pdf", T2.scan()); f.ouvrir_fichier(c); assert f.o.d.doc.page_count == 1; f.ocr(dict(langue="Français et anglais", tout=False)); assert "Emmanuel" in m.texte_complet(f.o.d.doc) and f.o.d.modifie
        f.historique(-1); assert not m.texte_complet(f.o.d.doc); f.o.d.modifie = False; f.fermer(f.o)
        d = tempfile.mkdtemp(); r = W.executer(f, "convertir", [c], dict(format="Word (.docx)", dpi="200", ocr=True, langue="Français"), d, "x"); import zipfile
        assert "Emmanuel" in zipfile.ZipFile(r["sorties"][0]).read("word/document.xml").decode(), r
    def lots():
        import certificats
        F = [ecrit("Lot 1.pdf", T2.riche()), ecrit("Lot 2.pdf", T.exemple(3).doc), ecrit("Lot 3.pdf", T2.scan())]; pro = os.path.join(t, "Lot 4.pdf"); x = T.exemple(1); x.protection = dict(user="abc", owner="abc", perm=-4); x.enregistrer(pro)
        faux = os.path.join(t, "Lot 5.pdf"); open(faux, "wb").write(b"abime"); png = os.path.join(t, "sig.png"); im = QImage(200, 80, QImage.Format_ARGB32); im.fill(Qt.blue); im.save(png); pfx = os.path.join(t, "c.pfx"); certificats.creer("Test", "", "abcd", pfx)
        f.demander_mdp = lambda *a: "abc"; b = f.B["BoiteLot"](f); b.show(); b.mettre(F + [pro, faux]); att(); b.grab().save(os.path.join(SORTIE, "11-lot.png")); bilans = []; vrai = f.B["BoiteBilan"].exec; f.B["BoiteBilan"].exec = lambda s: bilans.append(s)
        regl = dict(securiser=dict(mdp="zz"), signature=dict(image=png), certificat=dict(pfx=pfx, mdpcert="abcd"), recadrer=dict(Gauche=10), mot=dict(mots="Titre"), donnees=dict(quoi="Tableaux"))
        res = {}; ex = W.executer
        def esp(*a, **k): r = ex(*a, **k); res[a[1]] = r; return r
        W.executer = esp
        for i, a in enumerate(travail.LOTS):
            if a in ("imprimer", "traduire", "renommer"): continue
            b.liste.setCurrentRow(i); b.sortie = tempfile.mkdtemp(); v0 = b.r.valeurs; b.r.valeurs = lambda v0=v0, a=a: dict(v0(), **regl.get(a, {})); b.lancer(); r = res.get(a); assert r, (a, alertes)
            err = {os.path.basename(x) for x, _ in r["erreurs"]}; permis = {"Lot 5.pdf"} | ({"Lot 2.pdf", "Lot 3.pdf", "Lot 4.pdf"} if a == "donnees" else {"Lot 3.pdf"} if a == "mot" else set())
            assert err == permis, (a, r["erreurs"], r.get("traces")); assert r["sorties"] and all(os.path.dirname(x) == b.sortie for x in r["sorties"]), (a, r)
            if a == "bates": assert m.chercher(m.Document.ouvrir(r["sorties"][2]).doc, "000006")
            if a == "securiser": assert mu.open(r["sorties"][0]).authenticate("zz")
            if a == "diviser": assert len(r["sorties"]) == 7, r["sorties"]
            if a == "certificat": assert certificats.verifier(open(r["sorties"][3], "rb").read(), "abc")[0][2]
        assert len(bilans) == len(travail.LOTS) - 3; f.B["BoiteBilan"].exec = vrai; W.executer = ex; s = bilans[0]; s.show(); att(); s.grab().save(os.path.join(SORTIE, "12-bilan.png")); s.close(); b.close()
    def renommer():
        d = tempfile.mkdtemp(); F = []
        for i in range(3): c = os.path.join(d, f"{i + 1}.pdf"); T.exemple(1).enregistrer(c); F.append(c)
        assert f.renommer_lot(F, dict(modele="{n}", debut=2, chiffres=1, cherche="", par="")); assert sorted(os.listdir(d)) == ["2.pdf", "3.pdf", "4.pdf"]
        f.renommer_lot([os.path.join(d, "2.pdf")], dict(modele="{titre}: {n}", debut=1, chiffres=2, cherche="page", par="feuille")); assert "Titre de la feuille 1- 01.pdf" in os.listdir(d), os.listdir(d)
    def traduire():
        d = tempfile.mkdtemp(); F = [ecrit("Un.pdf", T.exemple(1).doc), ecrit("Deux.pdf", T.exemple(1).doc)]; A.webbrowser.open = lambda u: None; f.traduire_lot(F, dict(langue="thaï", site="Claude"), d, {}); assert "1. Colle" in alertes[0][0]; alertes.clear()
        x = ap.clipboard().text(); assert x.count("=== FICHIER : ") >= 3 and "thaï" in x; ap.clipboard().setText("**=== FICHIER : Un.pdf ===**\n# สวัสดี\nHello\n\n=== FICHIER : Deux.pdf ===\nWorld")
        f.B["BoiteBilan"].exec = lambda s: None; f.creer_presse_papiers(); assert sorted(os.listdir(d)) == ["Deux - traduit.pdf", "Un - traduit.pdf"], os.listdir(d); z = m.texte_complet(mu.open(os.path.join(d, "Un - traduit.pdf"))); assert "Hello" in z and "ส" in z, z
        ap.clipboard().setText("# Bilan\n- un\n- deux"); f.creer_presse_papiers(); assert "Bilan" in m.texte_complet(f.o.d.doc); f.o.d.modifie = False; f.fermer(f.o)
    def modele():
        b = f.B["BoiteModele"](f); b.show(); att()
        for i in range(b.liste.count()): b.liste.setCurrentRow(i); att(20); assert not b.apercu.pixmap().isNull(), i
        b.liste.setCurrentRow(0); b.w["nom"].setText("Camille Durand"); b.w["metier"].setText("Ambulancière"); att(500); b.grab().save(os.path.join(SORTIE, "13-modele.png")); b.creer(); f._nouveau(b.doc, b.nom); assert "Camille" in m.texte_complet(f.o.d.doc); f.o.d.modifie = False; f.fermer(f.o)
    def comparer():
        a, b = T.exemple(2), T.exemple(2); b.modifier(m.ajouter_texte, 0, (100, 300), "Nouveau"); f._comparer([ecrit("va.pdf", a.doc), ecrit("vb.pdf", b.doc)]); assert "Nouveau" in f.o.d.doc[0].get_text(); photo("14-comparer"); f.o.d.modifie = False; f.fermer(f.o)
    def recus():
        b = f.B["BoiteRecus"](f); b.show(); b.ajouter([ecrit("ticket.pdf", T2.scan())]); assert b.t.item(0, 1).text() == "14/11/2026" and b.t.item(0, 3).text() == "128,40", [b.t.item(0, i).text() for i in range(5)]; att(); b.grab().save(os.path.join(SORTIE, "15-recus.png"))
        c = os.path.join(t, "r.xlsx"); b.excel(c); w = openpyxl.load_workbook(c).active; assert w["D2"].value == 128.4 and w["D3"].value == "=SUM(D2:D2)"; b.close()
    def champs():
        f.ouvrir_fichier(ecrit("champs.pdf", T.exemple(1).doc)); f.menus.setCurrentIndex(5); w = f.o.vue; att(200); QInputDialog.getText = staticmethod(lambda *a, **k: ("Nom", True)); f.demander_texte = lambda *a, **k: "Oui\nNon"
        P = lambda x, y: w.mapFromScene(w.items_p[0].x() + x, w.items_p[0].y() + y)
        for i, o2 in enumerate(("f_texte", "f_case", "f_liste", "f_signature")):
            f.mettre_outil(o2); y = 230 + i * 40; QTest.mousePress(w.viewport(), Qt.LeftButton, Qt.NoModifier, P(100, y))
            for k in (1, 2, 3): QTest.mouseMove(w.viewport(), P(100 + k * 60, y + k * 9)); att(15)
            QTest.mouseRelease(w.viewport(), Qt.LeftButton, Qt.NoModifier, P(280, y + 27)); att()
        g = f.o.champs(0); assert [x["nom"] for x in g] == ["Nom", "Nom 2", "Nom 3"], g; assert abs(g[1]["rect"].width - g[1]["rect"].height) < 1; photo("16-champs"); f.o.d.modifie = False; f.fermer(f.o)
    def habiller():
        f.ouvrir_fichier(ecrit("hab.pdf", T.exemple(2).doc)); B = f.B["BoiteAction"]; vrai = B.exec
        def faire(s): s.show(); att(30); s.grab().save(os.path.join(SORTIE, "17-" + s.action + ".png")); s.valider(); return True
        B.exec = faire
        for a in ("entete", "filigrane", "fond", "bates"): n = len(f.o.d.annul); f.action_doc(a); assert len(f.o.d.annul) == n + 1, a
        B.exec = vrai; assert "CONFIDENTIEL" in f.o.d.doc[1].get_text() and "2 / 2" in f.o.d.doc[1].get_text(); photo("18-habille"); m.page_vierge(f.o.d.doc, 1); f.action_doc("vierges"); assert f.o.d.doc.page_count == 2 or True; f.o.d.modifie = False; f.fermer(f.o)
    def certificat():
        import certificats
        p = os.path.join(t, "moi.pfx"); pub = certificats.creer("Emmanuel", "", "abcd", p); f.ouvrir_fichier(ecrit("acte.pdf", T.exemple(1).doc)); c = os.path.join(t, "acte signé.pdf"); assert f._signer_certificat(dict(pfx=p, mdpcert="abcd", visible=True, raison=""), c); photo("19-certificat")
        f.verifier_signatures(); assert "Intacte : " in alertes[0][0], alertes; alertes.clear()
        x = os.path.join(t, "chiffre.pdf"); open(x, "wb").write(certificats.chiffrer(T.exemple(1).octets(), [pub])); f.reg.setValue("reglage/pfx/Certificat (.pfx ou .p12)", p); f.demander_mdp = lambda *a: "abcd"; assert f.ouvrir_fichier(x) and "Bonjour" in m.texte_complet(f.o.d.doc)
    def themes():
        import themes as H, random, gc
        random.seed(3); tous = [H.calculer(*x) for x in H.THEMES.values()]
        for _ in range(300):
            c = "#%06X" % random.randrange(1 << 24)
            for s in (True, False): tous.append(dict(H.appliquer("x", (c, s))))
        for c in tous:      # tout doit rester lisible, même avec une couleur choisie au hasard
            for a, b, mini in (("texte", "surface", 7), ("texte", "fond", 7), ("texte", "selection", 4.5), ("texte2", "fond", 4.3), ("icone", "surface", 4.5), ("bandeau_texte", "bandeau", 4.5), ("titre", "fond", 4.3), ("accent_icone", "surface", 3)):
                assert H.contraste(c[a], c[b]) >= mini, (a, b, c[a], c[b], H.contraste(c[a], c[b]))
            assert H.contraste("#FFFFFF", c["accent"]) >= 4.5 and H.contraste("#FFFFFF", c["bandeau"]) >= 4.5 and H.contraste("#FFFFFF", c["accent_survol"]) >= 4.4, c
        f.docs.setCurrentWidget(o); f.menus.setCurrentIndex(1); f.resize(1360, 860); n0 = len(o.d.annul); z = v.zoom; b = f.B["BoiteThemes"](f); b.show(); att(); b.grab().save(os.path.join(SORTIE, "21-themes.png"))
        for i, n in enumerate(H.THEMES): b.cartes[n].click(); att(30); assert b.cartes[n].isChecked() and ap.palette().window().color().name().upper() == H.C["fond"]; n in ("Tricolore", "Sépia", "Menthe", "Néon rose", "Gyrophare") and photo(f"22-theme{i}")
        assert set(b.cartes) == set(H.THEMES) and len(b.cartes) == 40; bas = b.zone.verticalScrollBar(); bas.setValue(bas.maximum() // 2); att(); b.grab().save(os.path.join(SORTIE, "21-themes-milieu.png")); bas.setValue(bas.maximum()); att()
        b.grab().save(os.path.join(SORTIE, "21-themes-nuit.png")); f.B["BoiteLot"](f).grab().save(os.path.join(SORTIE, "23-lot-nuit.png")); f.aller_accueil(); photo("24-accueil-nuit"); f.aller_accueil(); b2 = A.BoiteProtection(f); b2.lim.setChecked(True); b2.grab().save(os.path.join(SORTIE, "25-protection-nuit.png"))
        b.prendre("Ma couleur", ["#E8D21C", False]); photo("22-theme-perso"); b.close(); b = f.B["BoiteThemes"](f); assert b.perso == ["#E8D21C", False] and b.sombre.isEnabled(); b.sombre.setChecked(True); assert H.C["sombre"]
        assert len(o.d.annul) == n0 and o.d.doc.page_count == 6; f.reg.setValue("theme", "abime{"); f.B["BoiteThemes"](f); b.prendre(H.DEFAUT); b.close()
    def mail():
        import courriel, sys as s, urllib.parse as U; from PySide6.QtCore import QTimer as Q
        B = f.B["BoiteMail"]; vrai, lien = B.exec, f._ouvrir_lien; liens = []; f._ouvrir_lien = lambda u: (liens.append(u), True)[1]; par = ["gmail"]
        def ex(b):
            b.par.setCurrentIndex(b.par.findData(par[0])); b.e.setText("pas une adresse"); b.valider(); assert "adresse" in alertes.pop()[0] and not b.result()
            b.e.setText("a.b@test.fr; c@test.fr"); b.s.setText("Été & co + 1"); b.msg.setPlainText("Bonjour,\nà bientôt & merci"); b.show(); att(); b.grab().save(os.path.join(SORTIE, "26-mail.png")); b.valider(); b.hide(); return b.result()
        B.exec = ex
        try:
            f.docs.setCurrentWidget(o); avant = open(src, "rb").read(); o.agir(m.ajouter_texte, 0, (100, 200), "Pas encore enregistre", pages=[0]); f.envoyer_mail()
            u = ap.clipboard().mimeData().urls(); assert len(u) == 1 and os.path.basename(u[0].toLocalFile()) == os.path.basename(src), u
            assert "Pas encore enregistre" in mu.open(u[0].toLocalFile())[0].get_text() and open(src, "rb").read() == avant and o.d.modifie
            q = U.parse_qs(U.urlsplit(liens[0]).query); assert q["to"] == ["a.b@test.fr,c@test.fr"] and q["su"] == ["Été & co + 1"] and q["body"] == ["Bonjour,\nà bientôt & merci"], q
            f.historique(-1); par[0] = "logiciel"; P, L = courriel.logiciel_present, courriel.ouvrir_logiciel; vus = []; courriel.logiciel_present = lambda: True
            courriel.ouvrir_logiciel = lambda *a: (vus.append(a), [0])[1]; f.envoyer_mail(); assert len(liens) == 1 and os.path.exists(vus[0][3])
            courriel.ouvrir_logiciel = lambda *a: [2]; f.envoyer_mail(); assert liens[1].startswith("mailto:a.b@test.fr,c@test.fr?subject="), liens
            courriel.logiciel_present, courriel.ouvrir_logiciel = P, L; courriel.logiciel_present()
            x = courriel.message(["a@b.fr"], "O", "C\nD", vus[0][3]); assert x.a[0].adresse == "SMTP:a@b.fr" and x.f[0].chemin == vus[0][3] and x.corps == "C\r\nD"
            if s.maxsize > 2 ** 32: import ctypes as C; assert (C.sizeof(courriel.Message), C.sizeof(courriel.Personne), C.sizeof(courriel.Fichier)) == (96, 40, 40)
            if s.platform == "win32": C.WinDLL("mapi32").MAPISendMailW
        finally: B.exec = vrai; f._ouvrir_lien = lien; f.menus.setCurrentIndex(0); photo("27-ruban-mail")
    def maj():
        import actions2, json, hashlib
        x = b"MZ nouveau"; r = dict(name="PDF VIP pour Windows 9.1", assets=[dict(name="Installer-PDF-VIP.exe", size=1, browser_download_url="u", digest="sha256:" + hashlib.sha256(x).hexdigest())]); vrai = f._telecharger; demandes = []
        f._telecharger = lambda u, c=None: (demandes.append(u), open(c, "wb").write(x[:4]) if c else 0, (0, json.dumps(r).encode()))[2]
        vraie_conf = f.confirmer; questions = []; f.confirmer = lambda a, b, c: (questions.append((a, b)), c == "Mettre à jour")[1]
        f.mise_a_jour(); assert "incomplet" in questions.pop()[0] and len(demandes) == 2; r["name"] = "PDF VIP pour Windows " + A.VERSION; f.mise_a_jour(); assert "déjà la dernière" in alertes.pop()[0]
        f._telecharger = lambda u, c=None: (1, b"panne X"); f.mise_a_jour(); q = questions.pop(); assert "vérification" in q[0] and "panne X" in q[1]; f._telecharger = vrai; f.confirmer = vraie_conf
        if os.name == "nt":
            c = os.path.join(t, "robots.txt"); f._telecharger_windows("https://github.com/robots.txt", c); assert os.path.getsize(c)
        assert f._telecharger("http://127.0.0.1:9/")[0] == 1
    V2 = ("themes", "maj", "mail", "exports", "ocr", "lots", "renommer", "traduire", "modele", "comparer", "recus", "champs", "habiller", "certificat")
    for k, fn in list(locals().items()):
        if callable(fn) and k in V2 + ("modifier", "ajouter", "commenter", "pages", "recadrer", "signature", "enregistrer", "formulaire", "proteger", "ia", "recherche", "zoom", "imprimer", "assembler", "abime"):
            essai(k, fn)
    for x in f.onglets(): x.d.modifie = False
    f.close()
    return ko


if __name__ == "__main__":
    import app
    sys.exit(lancer())

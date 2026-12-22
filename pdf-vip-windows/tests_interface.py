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
        import contextlib, tests_moteur
        with contextlib.redirect_stdout(j):
            ko = tests_moteur.tout()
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
        f.menus.setCurrentIndex(4); b = A.BoiteSignature(f); b.show(); att()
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
        ouvert = []; A.webbrowser.open = ouvert.append; f.docs.setCurrentWidget(o); f.menus.setCurrentIndex(6); photo("9-ia")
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
    def assembler():
        f._assembler([src, src], "F.pdf"); assert f.o.d.doc.page_count == 12; f.o.d.modifie = False; f.fermer(f.o)
        b = A.BoiteDivision(f, 6); b.n.setValue(4); b.valider(); assert [len(g) for g in b.groupes] == [4, 2]
    def abime():
        c = os.path.join(t, "abime.pdf"); open(c, "wb").write(open(src, "rb").read()[:900]); r = f.ouvrir_fichier(c); assert r or alertes; alertes.clear()
        if r: f.o.d.modifie = False; f.fermer(f.o)
        c = os.path.join(t, "faux.pdf"); open(c, "wb").write(b"pas un pdf"); assert not f.ouvrir_fichier(c) and alertes; alertes.clear()
        assert not f.ouvrir_fichier(os.path.join(t, "absent.pdf")) and alertes; alertes.clear()
    for k, fn in list(locals().items()):
        if callable(fn) and k in ("modifier", "ajouter", "commenter", "pages", "recadrer", "signature", "enregistrer", "formulaire", "proteger", "ia", "recherche", "zoom", "imprimer", "assembler", "abime"):
            essai(k, fn)
    for x in f.onglets(): x.d.modifie = False
    f.close()
    return ko


if __name__ == "__main__":
    import app
    sys.exit(lancer())

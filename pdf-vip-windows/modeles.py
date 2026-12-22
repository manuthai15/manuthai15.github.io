"""Modèles à remplir : CV, lettre, affiche, facture, attestation… Mises en page originales."""
import html
import re
from datetime import date

import pymupdf as mu

import moteur as m
import outils

A4 = mu.paper_rect("a4")
AUJ = lambda: date.today().strftime("%d/%m/%Y")
TEINTES = {"Bleu": (.11, .27, .52), "Vert": (.1, .42, .34), "Bordeaux": (.5, .13, .22), "Gris foncé": (.2, .23, .28), "Orange": (.82, .4, .08)}
_ID = [("nom", "Nom et prénom", 0, ""), ("contact", "Adresse, téléphone, e-mail (un par ligne)", 1, "")]
# clé -> (titre, description, champs (clé, libellé, plusieurs lignes ?, valeur de départ))
MODELES = {
    "cv1": ("CV avec colonne de couleur", "Coordonnées et compétences à gauche, parcours à droite.", _ID + [
        ("metier", "Métier ou poste visé", 0, ""), ("profil", "Présentation en quelques phrases", 1, ""),
        ("exp", "Expériences (« Dates | Poste, lieu », puis les détails)", 1, "2022 - aujourd'hui | Poste, entreprise, ville\nCe que tu fais au quotidien\n\n2018 - 2022 | Poste précédent, entreprise, ville\nTes missions"),
        ("form", "Formations et diplômes (même présentation)", 1, "2017 | Diplôme, établissement"), ("comp", "Compétences (une par ligne)", 1, ""),
        ("lang", "Langues (une par ligne)", 1, ""), ("loisirs", "Centres d'intérêt (un par ligne)", 1, "")]),
    "cv2": ("CV classique", "Sobre, sur une colonne. Passe bien partout.", None),
    "lettre": ("Lettre", "Motivation, réclamation, demande, courrier.", _ID + [("dest", "Destinataire (nom, adresse)", 1, ""), ("lieu", "Lieu et date", 0, "Nice, le " + AUJ()),
               ("objet", "Objet", 0, ""), ("texte", "Texte de la lettre", 1, "Madame, Monsieur,\n\n\n\nJe vous prie d'agréer, Madame, Monsieur, mes salutations distinguées.")]),
    "affiche": ("Affiche", "Événement, annonce, information.", [("titre", "Titre", 0, "GRAND ÉVÉNEMENT"), ("sous", "Phrase d'accroche", 0, ""), ("quand", "Date et heure", 0, ""), ("lieu", "Lieu", 0, ""),
                ("texte", "Informations", 1, ""), ("contact", "Contact", 0, "")]),
    "facture": ("Facture ou devis", "Calcule les totaux toute seule.", [("type", "Facture ou Devis", 0, "Facture"), ("num", "Numéro", 0, f"{date.today():%Y}-001"), ("date", "Date", 0, AUJ()),
                ("nom", "Ton nom ou ton entreprise", 0, ""), ("contact", "Tes coordonnées et ton SIRET", 1, ""), ("dest", "Client (nom, adresse)", 1, ""),
                ("lignes", "Prestations : description | quantité | prix unitaire HT", 1, "Formation, une journée | 1 | 500"), ("tva", "TVA en % (0 si tu n'en factures pas)", 0, "0"),
                ("notes", "Conditions de règlement et mentions", 1, "Paiement à 30 jours par virement.\nTVA non applicable, art. 293 B du CGI.")]),
    "attestation": ("Attestation", "De formation, de présence, sur l'honneur.", [("titre", "Titre", 0, "Attestation de formation"), ("organisme", "Organisme ou personne qui atteste", 0, ""),
                    ("nom", "Nom de la personne", 0, ""), ("texte", "Texte", 1, "a suivi avec assiduité la formation\n« … »\nd'une durée de 7 heures."), ("lieu", "Lieu et date", 0, "Nice, le " + AUJ()), ("signe", "Nom et qualité du signataire", 0, "")]),
    "recu": ("Reçu de paiement", "Pour confirmer une somme reçue.", [("num", "Numéro", 0, "1"), ("nom", "Reçu par (toi)", 0, ""), ("de", "Reçu de", 0, ""), ("montant", "Montant", 0, ""), ("lettres", "Montant en lettres", 0, ""),
             ("objet", "Pour", 0, ""), ("mode", "Mode de paiement", 0, "Virement"), ("lieu", "Lieu et date", 0, "Nice, le " + AUJ())]),
    "emargement": ("Feuille d'émargement", "Liste de présence à signer.", [("titre", "Titre", 0, "Feuille d'émargement"), ("info", "Formation, date, lieu, formateur", 1, ""), ("noms", "Participants (un par ligne)", 1, ""),
                   ("cols", "Colonnes de signature (séparées par une virgule)", 0, "Matin, Après-midi")]),
}
MODELES["cv2"] = MODELES["cv2"][:2] + (MODELES["cv1"][2],)

CSS = "*{font-family:sans-serif;line-height:1.35} p{margin:0 0 4px 0}"
e = lambda s: html.escape(s or "", False)
br = lambda s: "<br/>".join(e(x) for x in (s or "").strip().split("\n"))
hexa = lambda c: "#%02x%02x%02x" % tuple(int(x * 255) for x in c)


def _boite(p, r, h, css=""):
    """Pose du texte mis en forme ; réduit la taille si c'est trop long, sans jamais couper."""
    if h:
        p.insert_htmlbox(mu.Rect(r), h, css=CSS + css, scale_low=0)


def _parcours(t, c):
    """« Dates | Titre » suivi des détails."""
    r = []
    for l in (t or "").strip().split("\n"):
        if "|" in l:
            a, b = (e(x.strip()) for x in l.split("|", 1))
            r.append(f'<p style="margin-top:9px"><b style="font-size:12px">{b}</b><br/><span style="color:{c};font-size:10px">{a}</span></p>')
        elif l.strip():
            r.append(f'<p style="font-size:10.5px">{e(l.strip())}</p>')
    return "".join(r)


def _liste(t):
    return "".join(f"<p>{e(x.strip())}</p>" for x in (t or "").split("\n") if x.strip())


def _nombre(t):
    v = outils.montant(t or "0")
    if v is None:
        raise m.Refus(f"« {t} » n'est pas un nombre.")
    return v


def euros(v):
    return f"{v:,.2f}".replace(",", "\u00a0").replace(".", ",") + " €"


def creer(cle, v, teinte="Bleu"):
    """v : valeurs des champs. Renvoie un document PyMuPDF."""
    c = TEINTES[teinte]
    d = mu.open()
    p = d.new_page(width=A4.width, height=A4.height)
    globals()["_" + cle](d, p, {k: v.get(k, "") for k, *_ in MODELES[cle][2]}, c, hexa(c))
    return mu.open(stream=d.tobytes(garbage=3, deflate=True), filetype="pdf")


def _cv1(d, p, v, c, x):
    p.draw_rect((0, 0, 190, A4.height), color=None, fill=c)
    g = ""
    for t, k in (("Contact", "contact"), ("Compétences", "comp"), ("Langues", "lang"), ("Centres d'intérêt", "loisirs")):
        if v[k].strip():
            g += f'<p style="font-size:13px;margin:16px 0 5px 0"><b>{t}</b></p>' + _liste(v[k])
    _boite(p, (22, 60, 174, 810), g, "*{color:#ffffff;font-size:10.5px}")
    _boite(p, (214, 44, 565, 118), f'<p style="font-size:27px;color:{x};margin:0"><b>{e(v["nom"])}</b></p><p style="font-size:14px;color:#56637a">{e(v["metier"])}</p>')
    h = f'<p style="font-size:11px">{br(v["profil"])}</p>' if v["profil"].strip() else ""
    for t, k in (("Expériences", "exp"), ("Formation", "form")):
        if v[k].strip():
            h += f'<p style="font-size:15px;color:{x};margin:16px 0 2px 0"><b>{t}</b></p>' + _parcours(v[k], x)
    _boite(p, (214, 128, 565, 810), h)


def _cv2(d, p, v, c, x):
    _boite(p, (56, 42, 539, 100), f'<p style="font-size:25px;margin:0"><b>{e(v["nom"])}</b></p><p style="font-size:14px;color:{x}">{e(v["metier"])}</p>')
    _boite(p, (56, 102, 539, 124), f'<p style="font-size:10px;color:#56637a">{"  ·  ".join(e(i.strip()) for i in v["contact"].split(chr(10)) if i.strip())}</p>')
    p.draw_line((56, 128), (539, 128), color=c, width=1.5)
    h = f'<p style="font-size:11px">{br(v["profil"])}</p>' if v["profil"].strip() else ""
    for t, k in (("Expériences", "exp"), ("Formation", "form")):
        if v[k].strip():
            h += f'<p style="font-size:14px;color:{x};margin:14px 0 2px 0"><b>{t}</b></p>' + _parcours(v[k], x)
    for t, k in (("Compétences", "comp"), ("Langues", "lang"), ("Centres d'intérêt", "loisirs")):
        if v[k].strip():
            h += f'<p style="font-size:14px;color:{x};margin:14px 0 4px 0"><b>{t}</b></p><p style="font-size:10.5px">{", ".join(e(i.strip()) for i in v[k].split(chr(10)) if i.strip())}</p>'
    _boite(p, (56, 138, 539, 806), h)


def _lettre(d, p, v, c, x):
    _boite(p, (62, 56, 300, 150), f'<p style="font-size:12px;color:{x}"><b>{e(v["nom"])}</b></p><p style="font-size:10.5px">{br(v["contact"])}</p>')
    _boite(p, (330, 150, 540, 235), f'<p style="font-size:11px">{br(v["dest"])}</p>')
    _boite(p, (330, 245, 540, 265), f'<p style="font-size:11px">{e(v["lieu"])}</p>')
    if v["objet"].strip():
        _boite(p, (62, 285, 540, 305), f'<p style="font-size:11px"><b>Objet : {e(v["objet"])}</b></p>')
    _boite(p, (62, 320, 540, 720), "".join(f'<p style="font-size:11.5px;margin-bottom:9px">{br(i)}</p>' for i in re.split(r"\n\s*\n", v["texte"].strip())))
    _boite(p, (330, 730, 540, 790), f'<p style="font-size:11.5px">{e(v["nom"])}</p>')


def _affiche(d, p, v, c, x):
    p.draw_rect(p.rect, color=None, fill=c)
    p.draw_rect((28, 28, 567, 814), color=(1, 1, 1), width=1.5)
    _boite(p, (50, 80, 545, 290), f'<p style="font-size:62px;line-height:1.1;color:#fff;text-align:center"><b>{e(v["titre"])}</b></p>')
    _boite(p, (60, 300, 535, 370), f'<p style="font-size:22px;color:#fff;text-align:center">{e(v["sous"])}</p>')
    p.draw_rect((50, 390, 545, 520), color=None, fill=(1, 1, 1), radius=.08)
    _boite(p, (62, 404, 533, 508), f'<p style="font-size:29px;color:{x};text-align:center"><b>{e(v["quand"])}</b></p><p style="font-size:21px;color:#222;text-align:center">{e(v["lieu"])}</p>')
    _boite(p, (70, 545, 525, 735), f'<p style="font-size:19px;color:#fff;text-align:center">{br(v["texte"])}</p>')
    _boite(p, (60, 750, 535, 800), f'<p style="font-size:16px;color:#fff;text-align:center">{e(v["contact"])}</p>')


def _facture(d, p, v, c, x):
    rangs, ht = [], 0
    for l in v["lignes"].split("\n"):
        if not l.strip():
            continue
        q = [i.strip() for i in l.split("|")] + ["", ""]
        n, pu = _nombre(q[1] or "1"), _nombre(q[2] or "0")
        s = round(n * pu + 1e-9, 2)
        ht += s
        rangs.append((q[0], f"{n:g}".replace(".", ","), euros(pu), euros(s)))
    taux = _nombre(v["tva"] or "0")
    tva = round(ht * taux / 100 + 1e-9, 2)
    _boite(p, (50, 46, 300, 150), f'<p style="font-size:15px;color:{x}"><b>{e(v["nom"])}</b></p><p style="font-size:10px">{br(v["contact"])}</p>')
    _boite(p, (320, 46, 545, 110), f'<p style="font-size:26px;color:{x};text-align:right;margin:0"><b>{e(v["type"])}</b></p><p style="font-size:11px;text-align:right">N° {e(v["num"])}<br/>Date : {e(v["date"])}</p>')
    _boite(p, (320, 135, 545, 220), f'<p style="font-size:9px;color:#56637a">Client</p><p style="font-size:11.5px">{br(v["dest"])}</p>')
    y, X, page = 245, (50, 330, 385, 465, 545), p

    def tete(page, y):
        page.draw_rect((50, y, 545, y + 22), color=None, fill=c)
        for i, t in enumerate(("Description", "Quantité", "Prix unitaire HT", "Total HT")):
            _boite(page, (X[i] + 5, y + 4, X[i + 1] - 5, y + 21), f'<p style="font-size:9.5px;color:#fff;{"text-align:right" if i else ""}"><b>{t}</b></p>')
        return y + 22
    y = tete(page, y)
    for r in rangs:
        h = 20 + 12 * (len(r[0]) // 52)
        if y + h > 760:
            page = d.new_page(width=A4.width, height=A4.height)
            y = tete(page, 50)
        for i, t in enumerate(r):
            _boite(page, (X[i] + 5, y + 4, X[i + 1] - 5, y + h), f'<p style="font-size:10.5px;{"text-align:right" if i else ""}">{e(t)}</p>')
        y += h
        page.draw_line((50, y), (545, y), color=(.8, .83, .88), width=.6)
    if y > 640:
        page = d.new_page(width=A4.width, height=A4.height)
        y = 40
    y += 12
    for t, s, gros in (("Total HT", ht, 0), (f"TVA {taux:g} %".replace(".", ","), tva, 0), ("Total à payer" if taux == 0 else "Total TTC", ht + tva, 1)):
        if gros:
            page.draw_rect((330, y - 2, 545, y + 22), color=None, fill=(.93, .95, .98))
        st = "font-size:13px;font-weight:bold" if gros else "font-size:11px"
        _boite(page, (335, y + 1, 440, y + 22), f'<p style="{st}">{t}</p>')
        _boite(page, (440, y + 1, 540, y + 22), f'<p style="{st};text-align:right">{euros(s)}</p>')
        y += 22
    notes = "\n".join(l for l in v["notes"].split("\n") if not (taux and "TVA non applicable" in l))
    _boite(page, (50, y + 24, 545, y + 120), f'<p style="font-size:10px;color:#444">{br(notes)}</p>')


def _attestation(d, p, v, c, x):
    p.set_mediabox(mu.Rect(0, 0, A4.height, A4.width))
    W = p.rect.width
    p.draw_rect((24, 24, W - 24, 571), color=c, width=3)
    p.draw_rect((32, 32, W - 32, 563), color=c, width=.8)
    _boite(p, (80, 60, W - 80, 90), f'<p style="font-size:14px;color:#56637a;text-align:center">{e(v["organisme"])}</p>')
    _boite(p, (80, 105, W - 80, 165), f'<p style="font-size:36px;color:{x};text-align:center"><b>{e(v["titre"])}</b></p>')
    _boite(p, (80, 195, W - 80, 220), '<p style="font-size:14px;text-align:center">atteste que</p>' if v["organisme"].strip() else "")
    _boite(p, (80, 225, W - 80, 275), f'<p style="font-size:29px;text-align:center"><b>{e(v["nom"])}</b></p>')
    _boite(p, (100, 290, W - 100, 430), f'<p style="font-size:16px;text-align:center">{br(v["texte"])}</p>')
    _boite(p, (80, 460, 380, 485), f'<p style="font-size:12px">Fait à {e(v["lieu"])}</p>')
    _boite(p, (W - 340, 460, W - 80, 485), f'<p style="font-size:12px;text-align:center">{e(v["signe"])}</p>')


def _recu(d, p, v, c, x):
    p.set_mediabox(mu.Rect(0, 0, 595, 330))
    p.draw_rect((18, 18, 577, 312), color=c, width=1.5)
    _boite(p, (36, 30, 350, 70), f'<p style="font-size:25px;color:{x}"><b>Reçu n° {e(v["num"])}</b></p>')
    p.draw_rect((400, 32, 558, 66), color=None, fill=(.93, .95, .98))
    _boite(p, (404, 38, 554, 64), f'<p style="font-size:17px;text-align:center"><b>{e(v["montant"])}</b></p>')
    _boite(p, (36, 88, 558, 235), "".join(f'<p style="font-size:13px;margin-bottom:9px"><span style="color:#56637a">{t} : </span>{e(v[k])}</p>' for t, k in
           (("Reçu de", "de"), ("La somme de", "lettres" if v["lettres"].strip() else "montant"), ("Pour", "objet"), ("Mode de paiement", "mode"))))
    _boite(p, (36, 240, 300, 262), f'<p style="font-size:12px">{e(v["lieu"])}</p>')
    _boite(p, (330, 240, 558, 262), f'<p style="font-size:12px">Signature de {e(v["nom"])}</p>')


def _emargement(d, p, v, c, x):
    noms = [i.strip() for i in v["noms"].split("\n") if i.strip()] or [""] * 15
    cols = [i.strip() for i in v["cols"].split(",") if i.strip()] or ["Signature"]
    _boite(p, (45, 36, 550, 72), f'<p style="font-size:22px;color:{x}"><b>{e(v["titre"])}</b></p>')
    _boite(p, (45, 74, 550, 128), f'<p style="font-size:11px">{br(v["info"])}</p>')
    L = 330 / len(cols)

    def tete(p, y):
        p.draw_rect((45, y, 550, y + 24), color=c, fill=c, width=.6)
        for t, x0, w in [("Nom et prénom", 45, 175)] + [(t, 220 + i * L, L) for i, t in enumerate(cols)]:
            _boite(p, (x0 + 5, y + 5, x0 + w - 4, y + 22), f'<p style="font-size:10.5px;color:#fff"><b>{e(t)}</b></p>')
        return y + 24
    y = tete(p, 136)
    for n in noms:
        if y + 34 > 800:
            p = d.new_page(width=A4.width, height=A4.height)
            y = tete(p, 45)
        for x0, w in [(45, 175)] + [(220 + i * L, L) for i in range(len(cols))]:
            p.draw_rect((x0, y, x0 + w, y + 34), color=(.65, .7, .78), width=.6)
        _boite(p, (50, y + 9, 216, y + 32), f'<p style="font-size:11px">{e(n)}</p>')
        y += 34

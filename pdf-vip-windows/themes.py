"""Thèmes de couleurs de l'interface. Tout est calculé à partir de quelques couleurs, et la lisibilité est garantie."""
BLANC, NOIR = "#FFFFFF", "#000000"


def _rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def mix(a, b, t):
    return "#%02X%02X%02X" % tuple(round(x + (y - x) * t) for x, y in zip(_rgb(a), _rgb(b)))


def contraste(a, b):
    def lum(h):
        v = [x / 255 for x in _rgb(h)]
        v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
        return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + .05) / (y + .05)


def lisible(c, fond, vers, mini=4.5):
    """Rapproche une couleur du blanc ou du noir jusqu'à ce qu'elle se lise bien sur ce fond."""
    for i in range(41):
        r = mix(c, vers, i / 40)
        if contraste(r, fond) >= mini:
            return r
    return vers


# nom -> (bandeau, couleur principale, trait sous l'onglet actif, fond sombre ou None)
THEMES = {
    "Bleu VIP": ("#17336B", "#1F4E9E", "#F5B53D", None),
    "Émeraude": ("#0F4A3C", "#177A5F", "#F2C14E", None),
    "Bordeaux": ("#5A1528", "#9A2643", "#F0B65A", None),
    "Violet": ("#3B2470", "#6540B5", "#F2A65A", None),
    "Terracotta": ("#7A3214", "#B5501F", "#FFD27A", None),
    "Rose": ("#8A1F57", "#C22F7C", "#FFD1E6", None),
    "Lagon": ("#0B4A5E", "#0E7490", "#7FE3D4", None),
    "Ardoise": ("#2B323D", "#4A5668", "#9FB3CC", None),
    "Nuit bleue": ("#10182B", "#3E7BE0", "#F5B53D", "#1A2130"),
    "Noir et or": ("#0C0C0D", "#A87914", "#F2C14E", "#1B1B1D"),
    "Forêt de nuit": ("#0C1F19", "#2A8C68", "#8FE0B4", "#17231F"),
    "Violet de nuit": ("#180F2C", "#8557E0", "#F2A65A", "#211B30"),
}
DEFAUT = "Bleu VIP"
C = {}      # couleurs du thème actif, par rôle


def calculer(bandeau, accent, trait, fond=None):
    bandeau, accent = lisible(bandeau, "#E6ECF5", NOIR, 5), lisible(accent, BLANC, NOIR)
    d = dict(bandeau=bandeau, bandeau_survol=mix(bandeau, BLANC, .16), bandeau_texte=mix(bandeau, BLANC, .86), trait=lisible(trait, bandeau, BLANC, 3), accent=accent, accent_survol=mix(accent, BLANC, .14) if contraste(mix(accent, BLANC, .14), BLANC) >= 4.5 else mix(accent, NOIR, .12))
    if fond is None:
        t = mix("#1C2029", accent, .1)
        d.update(surface=BLANC, fond=mix(BLANC, accent, .035), survol=mix(BLANC, accent, .08), selection=mix(BLANC, accent, .16), toile=mix("#DFE2E7", accent, .06), onglets=mix("#EBEDF1", accent, .04),
                 inactif=mix(BLANC, accent, .05), ligne=mix("#D8DCE3", accent, .06), bord=mix("#C6CCD6", accent, .08), glissiere=mix("#B6BDC9", accent, .1), glissiere_survol=mix("#8C95A5", accent, .15),
                 bord_actif=mix(accent, BLANC, .32), texte=t, texte2=mix("#5B6372", accent, .1), icone=mix("#3A4252", accent, .18), eteint="#A9B0BC", titre=lisible(bandeau, BLANC, NOIR), accent_icone=accent, alerte="#FFF1D6", bulle=t)
    else:
        m = lambda t: mix(fond, BLANC, t)
        clair = lisible(mix(accent, BLANC, .4), m(.06), BLANC, 5)
        d.update(surface=m(.06), fond=fond, survol=m(.12), selection=mix(m(.06), accent, .42), toile=mix(fond, NOIR, .35), onglets=mix(fond, NOIR, .18), inactif=m(.03), ligne=m(.14), bord=m(.24), glissiere=m(.3), glissiere_survol=m(.42),
                 bord_actif=clair, texte="#E9EDF4", texte2="#AEB7C6", icone="#CDD5E2", eteint=m(.36), titre=BLANC, accent_icone=clair, alerte=mix(fond, "#C98A12", .4), bulle=mix(fond, NOIR, .5))
    d["sombre"] = fond is not None
    return d


def appliquer(nom, perso=None):
    """Rend un thème actif. perso = (couleur, sombre) pour le thème « Ma couleur »."""
    if perso:
        c, sombre = perso
        v = (mix(c, NOIR, .72 if sombre else .38), c, "#F5B53D", mix("#1B1D22", c, .07) if sombre else None)
    else:
        v = THEMES.get(nom, THEMES[DEFAUT])
    C.clear()
    C.update(calculer(*v))
    return C


appliquer(DEFAUT)

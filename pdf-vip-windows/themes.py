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


# nom -> (bandeau, couleur principale, trait sous l'onglet actif, fond sombre ou None[, force de la teinte des fonds clairs])
THEMES = {
    "Bleu VIP": ("#17336B", "#1F4E9E", "#F5B53D", None),
    "Émeraude": ("#0F4A3C", "#177A5F", "#F2C14E", None),
    "Bordeaux": ("#5A1528", "#9A2643", "#F0B65A", None),
    "Violet": ("#3B2470", "#6540B5", "#F2A65A", None),
    "Terracotta": ("#7A3214", "#B5501F", "#FFD27A", None),
    "Rose": ("#8A1F57", "#C22F7C", "#FFD1E6", None),
    "Lagon": ("#0B4A5E", "#0E7490", "#7FE3D4", None),
    "Ardoise": ("#2B323D", "#4A5668", "#9FB3CC", None),
    "Côte d'Azur": ("#0A4F8C", "#0B76C4", "#FFD166", None),
    "Tricolore": ("#0B2A6B", "#C8102E", "#FFFFFF", None),
    "Soleil": ("#6B4700", "#946200", "#FFD400", None),
    "Mandarine": ("#8A3B00", "#C25400", "#FFC57A", None),
    "Cerise": ("#7A0C22", "#C8143C", "#FFB3C1", None),
    "Olive": ("#3E4617", "#66752A", "#E3D26F", None),
    "Chocolat": ("#3F2618", "#7A4A2E", "#E8B98A", None),
    "Jean": ("#24405E", "#3C6A98", "#E0A458", None),
    "Lavande": ("#4E3F7A", "#7457B8", "#F6C6EA", None, 3),
    "Menthe": ("#14524A", "#12806F", "#FFE08A", None, 3),
    "Pêche": ("#7E3A2A", "#BF5236", "#FFE0B5", None, 3),
    "Sépia": ("#4B3621", "#8A5A2B", "#E9C46A", None, 3.4),
    "Fleur de cerisier": ("#7D2E52", "#B8437A", "#FFE3EE", None, 3),
    "Ciel": ("#1D4E7A", "#1F76B5", "#FFF0A8", None, 3),
    "Tilleul": ("#34501C", "#527C22", "#F4E285", None, 3),
    "Sable": ("#5E4B2F", "#8C6A34", "#9ADBD0", None, 3),
    "Nuit bleue": ("#10182B", "#3E7BE0", "#F5B53D", "#1A2130"),
    "Noir et or": ("#0C0C0D", "#A87914", "#F2C14E", "#1B1B1D"),
    "Forêt de nuit": ("#0C1F19", "#2A8C68", "#8FE0B4", "#17231F"),
    "Violet de nuit": ("#180F2C", "#8557E0", "#F2A65A", "#211B30"),
    "Braise": ("#1C0D0A", "#D2512A", "#FFB03B", "#241917"),
    "Rubis": ("#1E0A10", "#CC2F54", "#FFB3C1", "#26181D"),
    "Abysses": ("#04181F", "#138AA3", "#6FF0E0", "#11222A"),
    "Aurore boréale": ("#0A1A2A", "#1E9A78", "#B794F6", "#152330"),
    "Néon rose": ("#14061C", "#D62E9B", "#4DF3F0", "#1E1426"),
    "Néon vert": ("#07140A", "#23913B", "#B6FF3C", "#141D16"),
    "Bangkok la nuit": ("#1A0B2E", "#C04A1A", "#FF5FC8", "#231833"),
    "Café": ("#17100B", "#9A6636", "#F0CFA0", "#221B16"),
    "Graphite": ("#141517", "#66707F", "#D7DCE4", "#1F2124"),
    "Noir total": ("#000000", "#3A72D8", "#FFFFFF", "#050506"),
    "Prune": ("#1A0A1C", "#A04AA8", "#FFC9A3", "#251827"),
    "Gyrophare": ("#07112B", "#2468F0", "#FF4B4B", "#121A30"),
}
DEFAUT = "Bleu VIP"
FAMILLES = (("Clairs", lambda x: not x[3] and len(x) == 4), ("Pastel", lambda x: len(x) > 4), ("Sombres", lambda x: x[3]))
C = {}      # couleurs du thème actif, par rôle


def calculer(bandeau, accent, trait, fond=None, teinte=1):
    bandeau, accent = lisible(bandeau, "#E6ECF5", NOIR, 5), lisible(accent, BLANC, NOIR)
    d = dict(bandeau=bandeau, bandeau_survol=mix(bandeau, BLANC, .16), bandeau_texte=mix(bandeau, BLANC, .86), trait=lisible(trait, bandeau, BLANC, 3), accent=accent, accent_survol=mix(accent, BLANC, .14) if contraste(mix(accent, BLANC, .14), BLANC) >= 4.5 else mix(accent, NOIR, .12))
    if fond is None:
        t = mix("#1C2029", accent, .1)
        d.update(surface=mix(BLANC, accent, .02 * (teinte - 1)), fond=mix(BLANC, accent, .035 * teinte), survol=mix(BLANC, accent, .05 + .03 * teinte), selection=mix(BLANC, accent, .13 + .03 * teinte), toile=mix("#DFE2E7", accent, .06 * teinte), onglets=mix("#EBEDF1", accent, .04 * teinte),
                 inactif=mix(BLANC, accent, .05 * teinte), ligne=mix("#D8DCE3", accent, .06), bord=mix("#C6CCD6", accent, .08), glissiere=mix("#B6BDC9", accent, .1), glissiere_survol=mix("#8C95A5", accent, .15),
                 bord_actif=mix(accent, BLANC, .32), texte=t, texte2=mix("#5B6372" if teinte == 1 else "#4B5260", accent, .1), icone=mix("#3A4252", accent, .18), eteint="#A9B0BC", titre=lisible(bandeau, BLANC, NOIR), accent_icone=accent, alerte="#FFF1D6", bulle=t)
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

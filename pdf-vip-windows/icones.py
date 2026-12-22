"""Icônes et logo de PDF VIP (dessins originaux)."""
from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

ENCRE = "#33415C"
ACCENT = "#1F4E9E"

LOGO = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">
<defs><linearGradient id="f" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2C6BD1"/><stop offset="1" stop-color="#122F66"/></linearGradient>
<linearGradient id="o" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFD66B"/><stop offset="1" stop-color="#F0A422"/></linearGradient></defs>
<rect x="8" y="8" width="240" height="240" rx="56" fill="url(#f)"/>
<path d="M66 44h84l44 44v112a14 14 0 0 1-14 14H66a14 14 0 0 1-14-14V58a14 14 0 0 1 14-14z" fill="#fff"/>
<path d="M150 44l44 44h-32a12 12 0 0 1-12-12z" fill="#B9CDEE"/>
<path d="M74 170l-9-58 30 21 28-41 28 41 30-21-9 58z" fill="url(#o)"/>
<rect x="74" y="178" width="98" height="13" rx="6.500" fill="url(#o)"/>
</svg>"""

F = 'fill="{c}" stroke="none"'
_D = {
    "ouvrir": '<path d="M3 19V6a1 1 0 0 1 1-1h5l2 2.500h8a1 1 0 0 1 1 1V10M3 19l3-9h16l-3 9z"/>',
    "nouveau": '<path d="M14 3H6v18h12V7zM14 3v4h4M12 11v6M9 14h6"/>',
    "enregistrer": '<path d="M4 4h13l3 3v13H4zM8 4v5h7V4M7 20v-7h10v7"/>',
    "enregistrersous": '<path d="M12 20H4V4h13l3 3v4M8 4v5h7V4M14 21l1-3 5-5 2 2-5 5z"/>',
    "imprimer": '<path d="M7 8V3h10v5M7 17H3V8h18v9h-4M7 14h10v7H7z"/>',
    "annuler": '<path d="M8 5L4 9l4 4M4 9h10a5.500 5.500 0 0 1 0 11h-4"/>',
    "retablir": '<path d="M16 5l4 4-4 4M20 9H10a5.500 5.500 0 0 0 0 11h4"/>',
    "curseur": '<path d="M6 3l13 9-6 1.500L10 20z"/>',
    "editer": '<path d="M3 6V4h11v2M8.500 4v13M6 17h5M14 20l1-3 5.500-5.500 2 2L17 19z"/>',
    "texte": '<path d="M4 7V4h12v3M10 4v14M7 18h6M19 13v7M15.500 16.500h7"/>',
    "image": '<rect x="3" y="4" width="18" height="16" rx="1.500"/><circle cx="8.500" cy="9.500" r="1.800"/><path d="M3 17l5-4 4 3 4-5 5 5"/>',
    "surligner": '<path d="M9 14l-1-3 8-8 5 5-8 8-3-1zM9 14l-3 3 2 1 2-2M3 21h18"/>',
    "souligner": '<path d="M7 4v7a5 5 0 0 0 10 0V4M5 20h14"/>',
    "barrer": '<path d="M17 7c-.5-2-2.300-3-5-3-3 0-5 1.300-5 3.500C7 11 17 11.500 17 16c0 2.500-2 4-5 4s-5-1.300-5.500-3.500M3 12h18"/>',
    "note": '<path d="M4 4h16v12h-9l-4 4v-4H4zM8 8.500h8M8 12h5"/>',
    "encre": '<path d="M4 20l1-4L16 5l3 3L8 19zM14 7l3 3M12 21c3-2 5 1 9-1"/>',
    "rectangle": '<rect x="4" y="6" width="16" height="12" rx="1"/>',
    "ellipse": '<ellipse cx="12" cy="12" rx="9" ry="6.500"/>',
    "trait": '<path d="M5 19L19 5"/>',
    "fleche": '<path d="M5 19L19 5M10 5h9v9"/>',
    "zone": '<rect x="3" y="5" width="18" height="14" rx="1.500"/><path d="M8 10V8.500h8V10M12 8.500v7M10.500 15.500h3"/>',
    "tournerg": '<path d="M4 4v5h5M4.500 9A8 8 0 1 1 4 13"/>',
    "tournerd": '<path d="M20 4v5h-5M19.500 9A8 8 0 1 0 20 13"/>',
    "supprimer": '<path d="M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14M10 11v6M14 11v6"/>',
    "inserer": '<path d="M13 3H5v18h6M13 3v4h4v3M13 3l4 4M17 13v8M13 17h8"/>',
    "extraire": '<path d="M13 3H5v18h12v-4M13 3v4h4M13 3l4 4v2M10 13h11M18 10l3 3-3 3"/>',
    "dupliquer": '<path d="M8 8h12v13H8zM16 8V3H4v13h4"/>',
    "vierge": '<path d="M14 3H6v18h12V7zM14 3v4h4"/>',
    "organiser": '<path d="M4 4h6v7H4zM14 4h6v7h-6zM4 14h6v7H4zM14 14h6v7h-6z"/>',
    "diviser": '<path d="M4 9V3h16v6M4 15v6h16v-6M2 12h3M8 12h3M14 12h3M20 12h2"/>',
    "fusionner": '<path d="M3 4h7v7H3zM14 4h7v7h-7zM6.500 11v3h11v-3M12 14v7M9 18l3 3 3-3"/>',
    "recadrer": '<path d="M7 2v15h15M2 7h15v15"/>',
    "compresser": '<path d="M4 4l6 6M10 5v5H5M20 4l-6 6M14 5v5h5M4 20l6-6M5 14h5v5M20 20l-6-6M19 14h-5v5"/>',
    "cadenas": '<rect x="5" y="11" width="14" height="10" rx="1.500"/><path d="M8 11V7.500a4 4 0 0 1 8 0V11M12 15v2"/>',
    "cadenasouvert": '<rect x="5" y="11" width="14" height="10" rx="1.500"/><path d="M8 11V7a4 4 0 0 1 7.700-1.500M12 15v2"/>',
    "caviarder": '<path d="M4 5h16M4 19h10"/><rect x="4" y="9" width="16" height="6" ' + F + '/>',
    "balai": '<path d="M20 3l-8 8M9 10l5 5-3 6-8-8zM6 13l5 5"/>',
    "signature": '<path d="M3 17c3-1 6-12 8-12s-2 11 0 11 2-4 4-4 0 4 2 4 2-1 4-1M3 21h18"/>',
    "coche": '<path d="M4 13l5 5L20 6"/>',
    "croix": '<path d="M5 5l14 14M19 5L5 19"/>',
    "date": '<rect x="3" y="5" width="18" height="16" rx="1.500"/><path d="M3 10h18M8 2.500V7M16 2.500V7M8 14h3v3H8z"/>',
    "aplatir": '<path d="M12 3l9 5-9 5-9-5zM3 13l9 5 9-5"/>',
    "etincelle": '<path d="M11 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2zM19 15v6M16 18h6"/>',
    "bulle": '<path d="M12 4c5 0 9 3 9 7s-4 7-9 7c-1 0-2 0-3-.4L4 20l1-4c-1.300-1.300-2-3-2-5 0-4 4-7 9-7zM8 11h.1M12 11h.1M16 11h.1"/>',
    "loupeplus": '<circle cx="10.500" cy="10.500" r="6.500"/><path d="M15.500 15.500L21 21M10.500 7.500v6M7.500 10.500h6"/>',
    "loupemoins": '<circle cx="10.500" cy="10.500" r="6.500"/><path d="M15.500 15.500L21 21M7.500 10.500h6"/>',
    "chercher": '<circle cx="10.500" cy="10.500" r="6.500"/><path d="M15.500 15.500L21 21"/>',
    "largeur": '<path d="M3 4v16M21 4v16M6 12h12M9 9l-3 3 3 3M15 9l3 3-3 3"/>',
    "pageentiere": '<path d="M6 3h12v18H6zM12 6v12M9.500 8.500L12 6l2.500 2.500M9.500 15.500L12 18l2.500-2.500"/>',
    "accueil": '<path d="M3 11l9-8 9 8M5 9.500V21h5v-6h4v6h5V9.500"/>',
    "haut": '<path d="M6 15l6-6 6 6"/>',
    "bas": '<path d="M6 9l6 6 6-6"/>',
}
_cache = {}


def rendre(svg, taille):
    im = QImage(taille, taille, QImage.Format_ARGB32_Premultiplied)
    im.fill(Qt.transparent)
    p = QPainter(im)
    QSvgRenderer(QByteArray(svg.encode())).render(p, QRectF(0, 0, taille, taille))
    p.end()
    return im


def icone(nom, couleur=ENCRE):
    if (nom, couleur) not in _cache:
        ic = QIcon()
        for mode, c in ((QIcon.Normal, couleur), (QIcon.Disabled, "#B4BCCA")):
            svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="%s" stroke-width="1.6" '
                   'stroke-linecap="round" stroke-linejoin="round">%s</svg>') % (c, _D[nom].replace("{c}", c))
            for t in (24, 48, 96):
                ic.addPixmap(QPixmap.fromImage(rendre(svg, t)), mode)
        _cache[nom, couleur] = ic
    return _cache[nom, couleur]


def logo():
    ic = QIcon()
    for t in (16, 24, 32, 48, 64, 128, 256):
        ic.addPixmap(QPixmap.fromImage(rendre(LOGO, t)))
    return ic


if __name__ == "__main__":      # fabrique logo.png et logo.ico
    import io
    from PySide6.QtCore import QBuffer
    from PySide6.QtGui import QGuiApplication
    from PIL import Image
    app = QGuiApplication([])
    ims = []
    for t in (256, 128, 64, 48, 32, 24, 16):
        b = QBuffer()
        b.open(QBuffer.ReadWrite)
        rendre(LOGO, t).save(b, "PNG")
        ims.append(Image.open(io.BytesIO(bytes(b.data()))))
    ims[0].save("logo.ico", sizes=[i.size for i in ims], append_images=ims[1:])
    rendre(LOGO, 1024).save("logo.png")

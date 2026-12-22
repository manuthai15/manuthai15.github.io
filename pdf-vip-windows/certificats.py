"""Signature et chiffrement par certificat (pyHanko)."""
import datetime
import io
import os

import moteur as m


def creer(nom, email, mdp, chemin):
    """Certificat personnel auto-signé, valable 5 ans."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives.serialization import pkcs12
    from cryptography.x509.oid import NameOID
    cle = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    att = [x509.NameAttribute(NameOID.COMMON_NAME, nom)] + ([x509.NameAttribute(NameOID.EMAIL_ADDRESS, email)] if email else [])
    s = x509.Name(att)
    now = datetime.datetime.now(datetime.timezone.utc)
    c = (x509.CertificateBuilder().subject_name(s).issuer_name(s).public_key(cle.public_key()).serial_number(x509.random_serial_number())
         .not_valid_before(now - datetime.timedelta(minutes=5)).not_valid_after(now + datetime.timedelta(days=5 * 365))
         .add_extension(x509.BasicConstraints(ca=False, path_length=None), True)
         .add_extension(x509.KeyUsage(True, True, True, False, False, False, False, False, False), True).sign(cle, hashes.SHA256()))
    m.ecrire(chemin, pkcs12.serialize_key_and_certificates(nom.encode(), cle, c, None, serialization.BestAvailableEncryption(mdp.encode())))
    pub = os.path.splitext(chemin)[0] + ".cer"
    m.ecrire(pub, c.public_bytes(serialization.Encoding.DER))
    return pub


def _signataire(pfx, mdp):
    from pyhanko.sign import signers
    s = signers.SimpleSigner.load_pkcs12(pfx, passphrase=mdp.encode() if mdp else None)
    if s is None:
        raise m.Refus("Mot de passe du certificat incorrect, ou certificat illisible.")
    return s


def nom_de(cert):
    return cert.subject.native.get("common_name") or cert.subject.human_friendly


def signer(donnees, pfx, mdp, visible=True, page=-1, raison="", mdp_pdf=None):
    from pyhanko import stamp
    from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    from pyhanko.pdf_utils.reader import PdfFileReader
    from pyhanko.sign import fields, signers
    s = _signataire(pfx, mdp)
    r = PdfFileReader(io.BytesIO(donnees), strict=False)
    n = 1 + len(list(r.embedded_signatures))
    w = IncrementalPdfFileWriter(io.BytesIO(donnees), strict=False)
    if r.encrypted:
        w.encrypt(mdp_pdf or "")
        if not hasattr(w._encrypt, "idnum"):        # dictionnaire de chiffrement écrit en direct (cas de MuPDF)
            from pyhanko.pdf_utils.generic import DictionaryObject
            w._encrypt = type("Direct", (DictionaryObject,), {"idnum": -1})(w._encrypt)
    champ = f"Signature{n}"
    style = None
    if visible:
        import pymupdf as mu
        d = mu.open(stream=donnees, filetype="pdf")
        if d.needs_pass:
            d.authenticate(mdp_pdf or "")
        pg = d[page]
        L, H = 190, 54
        k = (n - 1) % 5
        v = mu.Rect(pg.rect.width - L - 36, pg.rect.height - (H + 8) * (k + 1) - 28, pg.rect.width - 36, pg.rect.height - (H + 8) * k - 36)
        q = m.vers_pdf(pg, v) + (pg.cropbox.x0, pg.cropbox.y0) * 2
        mb = pg.mediabox
        haut = d.xref_get_key(pg.xref, "MediaBox")
        boite = (q.x0, mb.height - q.y1, q.x1, mb.height - q.y0)
        if haut[0] == "array":
            o = [float(x) for x in haut[1].strip("[]").split()]
            boite = (boite[0] + (o[0] if pg.cropbox.x0 < o[0] else 0), boite[1] + o[1], boite[2] + (o[0] if pg.cropbox.x0 < o[0] else 0), boite[3] + o[1])
        fields.append_signature_field(w, fields.SigFieldSpec(champ, on_page=pg.number, box=tuple(int(x) for x in boite)))
        style = stamp.TextStampStyle(stamp_text="Signé par %(signer)s\nle %(ts)s", border_width=1, timestamp_format="%d/%m/%Y à %H:%M")
    meta = signers.PdfSignatureMetadata(field_name=champ, reason=raison or None, md_algorithm="sha256")
    b = io.BytesIO()
    signers.PdfSigner(meta, signer=s, stamp_style=style).sign_pdf(w, output=b)
    return b.getvalue()


def verifier(donnees, mdp=None):
    """Liste de (nom, date, intact, couvre tout le fichier)."""
    from pyhanko.pdf_utils.reader import PdfFileReader
    from pyhanko.sign.validation import validate_pdf_signature
    r = PdfFileReader(io.BytesIO(donnees), strict=False)
    if r.encrypted:
        r.decrypt(mdp or "")
    res = []
    for s in r.embedded_signatures:
        try:
            v = validate_pdf_signature(s)
            res.append((nom_de(v.signing_cert), v.signer_reported_dt, bool(v.intact and v.valid), "ENTIRE" in str(v.coverage)))
        except Exception as x:
            res.append(("Signature illisible", None, False, False))
    return res


def chiffrer(donnees, certs):
    """Seuls les titulaires des certificats .cer choisis pourront ouvrir."""
    from pyhanko.keys import load_cert_from_pemder
    from pyhanko.pdf_utils import writer
    from pyhanko.pdf_utils.reader import PdfFileReader
    w = writer.copy_into_new_writer(PdfFileReader(io.BytesIO(donnees), strict=False))
    w.encrypt_pubkey([load_cert_from_pemder(c) for c in certs]) if hasattr(w, "encrypt_pubkey") else _chiffre(w, [load_cert_from_pemder(c) for c in certs])
    b = io.BytesIO()
    w.write(b)
    return b.getvalue()


def _chiffre(w, certs):
    from pyhanko.pdf_utils.crypt import PubKeySecurityHandler
    sh = PubKeySecurityHandler.build_from_certs(certs)
    w.security_handler = sh
    w._encrypt = w.add_object(sh.as_pdf_object())


def est_chiffre_certificat(donnees):
    return b"Adobe.PubSec" in donnees


def dechiffrer(donnees, pfx, mdp):
    from pyhanko.pdf_utils import writer
    from pyhanko.pdf_utils.crypt import SimpleEnvelopeKeyDecrypter
    from pyhanko.pdf_utils.reader import PdfFileReader
    k = SimpleEnvelopeKeyDecrypter.load_pkcs12(pfx, passphrase=mdp.encode() if mdp else None)
    if k is None:
        raise m.Refus("Mot de passe du certificat incorrect.")
    r = PdfFileReader(io.BytesIO(donnees), strict=False)
    if "FAILED" in str(r.decrypt_pubkey(k).status):
        raise m.Refus("Ce PDF n'a pas été chiffré pour ce certificat.")
    w = writer.copy_into_new_writer(r)
    b = io.BytesIO()
    w.write(b)
    return b.getvalue()

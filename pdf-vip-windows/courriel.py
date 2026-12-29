"""Envoi d'un PDF par mail : page Gmail, ou logiciel de messagerie de Windows (MAPI)."""
import ctypes as C
import os
import re
import sys
import threading
import urllib.parse

ANNULE = 1


def adresses(t):
    """Liste des adresses, ou None si l'une d'elles n'est pas correcte."""
    a = [x for x in re.split(r"[,;\s]+", t.strip()) if x]
    return a if all(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s.]+", x) for x in a) else None


def lien_gmail(a, objet, corps):
    q = urllib.parse.urlencode(dict(view="cm", fs="1", to=",".join(a), su=objet, body=corps), quote_via=urllib.parse.quote)
    return "https://mail.google.com/mail/?" + q


def lien_mailto(a, objet, corps):
    q = urllib.parse.urlencode(dict(subject=objet, body=corps.replace("\n", "\r\n")), quote_via=urllib.parse.quote)
    return "mailto:" + ",".join(urllib.parse.quote(x, safe="@") for x in a) + "?" + q


class Fichier(C.Structure):
    _fields_ = [("reserve", C.c_uint32), ("options", C.c_uint32), ("position", C.c_uint32), ("chemin", C.c_wchar_p), ("nom", C.c_wchar_p), ("type", C.c_void_p)]


class Personne(C.Structure):
    _fields_ = [("reserve", C.c_uint32), ("classe", C.c_uint32), ("nom", C.c_wchar_p), ("adresse", C.c_wchar_p), ("taille", C.c_uint32), ("ident", C.c_void_p)]


class Message(C.Structure):
    _fields_ = [("reserve", C.c_uint32), ("objet", C.c_wchar_p), ("corps", C.c_wchar_p), ("type", C.c_wchar_p), ("date", C.c_wchar_p), ("fil", C.c_wchar_p),
                ("options", C.c_uint32), ("de", C.POINTER(Personne)), ("nb_a", C.c_uint32), ("a", C.POINTER(Personne)), ("nb_f", C.c_uint32), ("f", C.POINTER(Fichier))]


def message(a, objet, corps, chemin):
    P = (Personne * max(1, len(a)))(*[Personne(0, 1, x, "SMTP:" + x, 0, None) for x in a])
    F = (Fichier * 1)(Fichier(0, 0, 0xFFFFFFFF, chemin, os.path.basename(chemin), None))
    return Message(0, objet, corps.replace("\n", "\r\n"), None, None, None, 0, None, len(a), P if a else None, 1, F)


def logiciel_present():
    """Un logiciel de messagerie est-il choisi par défaut dans Windows ?"""
    if sys.platform != "win32":
        return False
    import winreg
    for racine in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            nom = winreg.QueryValue(racine, r"Software\Clients\Mail")
        except OSError:
            continue
        if nom:
            return True
    return False


def ouvrir_logiciel(a, objet, corps, chemin):
    """Ouvre le message, fichier joint, sans bloquer PDF VIP. Renvoie une liste qui recevra le code (0 = réussi)."""
    fini = []

    def tache():
        try:
            fn = C.WinDLL("mapi32").MAPISendMailW
            fn.argtypes, fn.restype = [C.c_size_t, C.c_size_t, C.POINTER(Message), C.c_uint32, C.c_uint32], C.c_uint32
            fini.append(fn(0, 0, C.byref(message(a, objet, corps, chemin)), 0x1 | 0x8, 0))      # connexion si besoin + fenêtre du message
        except Exception:
            fini.append(-1)
    threading.Thread(target=tache, daemon=True).start()
    return fini

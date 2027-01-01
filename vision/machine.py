"""Ce que l'ordinateur peut donner : coeurs et mémoire libre. Marche sous Windows et Linux."""
import ctypes
import os
import sys

PAR_PROCESSUS = 250      # Mo par processus de lecture : 190 mesurés sous Linux, avec une marge
RESERVE = 650            # Mo pour le programme principal (460 mesurés) et un peu d'air


def memoire_libre():
    """Mémoire disponible en Mo, ou None si le système ne le dit pas."""
    if sys.platform == "win32":
        class Etat(ctypes.Structure):
            _fields_ = [("taille", ctypes.c_ulong), ("charge", ctypes.c_ulong)] + [
                (n, ctypes.c_ulonglong) for n in ("total", "libre", "page_total", "page_libre", "virt_total", "virt_libre", "ext")]
        e = Etat()
        e.taille = ctypes.sizeof(Etat)
        return e.libre // 2 ** 20 if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(e)) else None
    try:
        with open("/proc/meminfo") as f:
            return next(int(l.split()[1]) // 1024 for l in f if l.startswith("MemAvailable"))
    except (OSError, StopIteration):
        return None


limite = None             # nombre de lecteurs imposé par l'utilisateur (partie.py --lecteurs)


def equipiers(coeurs=None, libre=None):
    """Nombre de processus de lecture : jamais plus que les coeurs, ni que la mémoire libre."""
    if limite:
        return limite
    coeurs = coeurs or os.cpu_count() or 1
    libre = memoire_libre() if libre is None else libre
    place = coeurs if libre is None else (libre - RESERVE) // PAR_PROCESSUS
    return int(max(1, min(coeurs, place)))

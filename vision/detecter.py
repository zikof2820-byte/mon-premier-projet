"""Trouve les barres de vie, donc les unités : le joueur, les ennemis et les caisses.

La barre de vie est l'élément le plus stable du jeu : même forme pour tous les Brawlers.
On n'a donc pas besoin de connaître un Brawler pour le voir.
"""
from dataclasses import dataclass, field

import cv2
import numpy as np

from interface import lire_vie


@dataclass
class Unite:
    type: str          # moi, ennemi, caisse
    x: float           # centre de la barre
    y: float
    pieds_x: float     # position au sol
    pieds_y: float
    vie: int | None = None
    part: float | None = None   # part de la barre remplie
    note: float = 0.0
    extra: dict = field(default_factory=dict)


def largeur_barre(y, moi=False):
    """La caméra est inclinée : les barres du haut de l'écran sont un peu plus petites."""
    return (56.5 if moi else 49.5) + 0.0145 * y


def _somme(m, l, h):
    """Moyenne du masque dans la fenêtre de l x h dont (x, y) est le coin haut gauche."""
    return cv2.boxFilter(m, -1, (l, h), anchor=(0, 0), borderType=cv2.BORDER_CONSTANT)


def masques(image):
    t, s, v = cv2.split(cv2.cvtColor(image, cv2.COLOR_BGR2HSV))
    f = np.float32
    return dict(
        # rouge plein, ou rose pâle à blanc pendant l'éclair qui suit un coup reçu
        rouge=((((t >= 164) | (t <= 4)) & (s >= 70) & (v >= 160))
               | (((t >= 140) | (t <= 6)) & (s >= 22) & (v >= 205))).astype(f),
        vert=((t >= 44) & (t <= 66) & (s >= 105) & (v >= 165)).astype(f),
        blanc=((s <= 55) & (v >= 185)).astype(f),
        sombre=(v <= 105).astype(f),
        rose=(((t <= 10) | (t >= 174)) & (s >= 45) & (s <= 150) & (v >= 165)).astype(f),
    )


def candidats(m, couleur, moi, zone, seuil=2.1):
    """Coin gauche plein, chiffres blancs cernés de noir au-dessus, bord net à gauche."""
    c = m[couleur]
    h, l = c.shape
    plein = _somme(c, 6, 4)
    dehors = np.roll(_somme(c, 3, 4), 4, axis=1)
    blanc, sombre = _somme(m["blanc"], 26, 8), _somme(m["sombre"], 30, 10)
    dx, dy = (17 if moi else 13), 9
    decale = lambda a, x, y: cv2.warpAffine(a, np.float32([[1, 0, -x], [0, 1, y]]), (l, h))
    chiffres = np.minimum(decale(blanc, dx, dy) / .33, 1) * np.minimum(decale(sombre, dx - 2, dy + 1) / .25, 1)
    cadre = np.minimum(np.roll(_somme(m["sombre"], 6, 2), -5, axis=0) / .5, 1)
    note = plein + chiffres + .5 * (1 - dehors) + .3 * cadre
    note[:, :zone[0]] = 0
    note[:, zone[1] - 12:] = 0
    note[:10] = 0
    note[plein < .75] = 0
    note[chiffres < .45] = 0
    trouves = []
    while len(trouves) < 14:
        _, meilleur, _, (x, y) = cv2.minMaxLoc(note)
        if meilleur < seuil:
            break
        trouves.append((x, y, float(meilleur)))
        note[max(0, y - 14):y + 15, max(0, x - 45):x + 46] = 0
    return trouves


def remplissage(m, couleur, x, y, l):
    bande = m[couleur][y + 1:y + 4, x:x + round(l)]
    if bande.size == 0:
        return None
    pleins = np.nonzero(bande.mean(axis=0) >= .5)[0]
    return float(min(1, (pleins[-1] + 1) / l)) if len(pleins) else 0.0


def detecter(image, zone, lire=True):
    m = masques(image)
    unites = []
    for couleur, moi in (("vert", True), ("rouge", False)):
        for x, y, note in candidats(m, couleur, moi, zone):
            l = largeur_barre(y, moi)
            cx = x + l / 2
            if moi:
                genre = "moi"
            else:
                nom = m["rose"][max(0, y - 21):max(0, y - 9), max(0, int(cx) - 26):int(cx) + 26]
                genre = "ennemi" if nom.size and nom.mean() > .10 else "caisse"
            haut = 66 if genre != "caisse" else 45
            u = Unite(genre, cx, y + 2, cx, y + haut, part=remplissage(m, couleur, x, y, l), note=note)
            u.extra["nom"] = 0 if moi else round(float(nom.mean()) if nom.size else 0, 2)
            if lire:
                u.vie, u.extra["sur"] = lire_vie(image, cx, y)
            unites.append(u)
    miens = sorted((u for u in unites if u.type == "moi"), key=lambda u: -u.note)
    return miens[:1] + [u for u in unites if u.type != "moi"]

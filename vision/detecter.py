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
    type: str          # moi, allie, ennemi, caisse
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


def _aires(m):
    """Table des sommes : la moyenne de n'importe quel rectangle coûte ensuite quatre lectures."""
    return cv2.integral(m)


def _moyenne(aire, x, y, l, h):
    """Moyenne dans les rectangles l x h dont (x, y) sont les coins hauts gauches, coupés au bord."""
    b, d = aire.shape
    x0, x1, y0, y1 = np.clip(x, 0, d - 1), np.clip(x + l, 0, d - 1), np.clip(y, 0, b - 1), np.clip(y + h, 0, b - 1)
    return (aire[y1, x1] - aire[y0, x1] - aire[y1, x0] + aire[y0, x0]) / (l * h)


VERT, NOIR, CONTRASTE = 72, 130, .7      # à deux équipes seulement ; réglés sur les vidéos h et i


def masques(image, equipe=False):
    t, s, v = cv2.split(cv2.cvtColor(image, cv2.COLOR_BGR2HSV))
    f = np.uint8
    m = dict(
        # rouge plein, ou rose pâle à blanc pendant l'éclair qui suit un coup reçu
        rouge=((((t >= 164) | (t <= 4)) & (s >= 70) & (v >= 160))
               | (((t >= 140) | (t <= 6)) & (s >= 22) & (v >= 205))).astype(f),
        # ma barre : verte, puis elle clignote en jaune quand je suis blessé
        mienne=(((t >= 14) & (t <= 66) & (s >= 105) & (v >= 165))
                | ((t >= 25) & (t <= 66) & (s >= 60) & (v >= 210))).astype(f),
        vert=((t >= 44) & (t <= (VERT if equipe else 66)) & (s >= 105) & (v >= 165)).astype(f),
        # alliés en 3 contre 3 : barre bleu clair, nom bleu clair
        bleue=(((t >= 85) & (t <= 104) & (s >= 95) & (v >= 170))
               | ((t >= 80) & (t <= 105) & (s >= 40) & (v >= 215))).astype(f),
        blanc=((s <= 55) & (v >= 185)).astype(f),
        sombre=(v <= 105).astype(f),
        rose=(((t <= 10) | (t >= 145)) & (s >= 35) & (s <= 150) & (v >= 150)).astype(f),
    )
    if equipe:
        # le contour noir des chiffres devient gris dans une vidéo claire et compressée : il reste bien plus sombre qu'autour
        m["sombre"] |= ((v <= NOIR) & (v < CONTRASTE * cv2.blur(v, (15, 15)))).astype(f)
        # sous un bouclier, les barres sont presque blanches
        m["mienne"] |= ((t >= 25) & (t <= 66) & (s >= 35) & (v >= 215)).astype(f)
        # portraits et manches, en haut : ni unités, ni noms
        for x0, x1 in ((0, 256), (585, 695), (1024, 1280)):
            for c in ("mienne", "rouge", "bleue"):
                m[c][:58, x0:x1] = 0
    m["aires"] = {c: _aires(m[c]) for c in ("mienne", "rouge", "bleue", "blanc", "sombre")}
    return m


BOUCLIER = 8          # largeur, au début de la barre, cachée par le petit bouclier du 3 contre 3


def candidats(m, couleur, moi, zone, seuil=2.1, bouclier=False):
    """Coin gauche plein, chiffres blancs cernés de noir au-dessus, bord net à gauche."""
    aire = m["aires"]
    moy = lambda c, x, y, l, h: _moyenne(aire[c], x, y, l, h)
    a = aire[couleur]
    # d'abord les endroits assez pleins, puis tout le reste seulement là
    y, x = np.nonzero(a[4:, 6:] - a[:-4, 6:] - a[4:, :-6] + a[:-4, :-6] >= 18)
    dedans = (x >= zone[0]) & (x < zone[1] - 12) & (y >= 10)
    x, y = x[dedans], y[dedans]
    dx, dy = (17 if moi else 13) - bouclier * BOUCLIER, 9
    chiffres = np.minimum(moy("blanc", x + dx, y - dy, 26, 8) / .33, 1) * np.minimum(moy("sombre", x + dx - 2, y - dy - 1, 30, 10) / .25, 1)
    garde = chiffres >= .45
    x, y, chiffres = x[garde], y[garde], chiffres[garde]
    points = (moy(couleur, x, y, 6, 4) + chiffres + .5 * (1 - moy(couleur, x - 4, y, 3, 4))
              + .3 * np.minimum(moy("sombre", x, y + 5, 6, 2) / .5, 1))
    if bouclier:
        garde = moy("blanc", x - 9, y - 2, 8, 7) >= .3
        x, y, points = x[garde] - BOUCLIER, y[garde], points[garde] + .3
    trouves = []
    while len(trouves) < 14:
        if not len(points) or points.max() < seuil:
            break
        k = np.lexsort((x, y, -points))[0]
        trouves.append((int(x[k]), int(y[k]), float(points[k]), bouclier))
        loin = (abs(y - y[k]) > 14) | (abs(x - x[k]) > 45)
        x, y, points = x[loin], y[loin], points[loin]
    return trouves


def remplissage(m, couleur, x, y, l):
    bande = m[couleur][y + 1:y + 4, x:x + round(l)]
    if bande.size == 0:
        return None
    pleins = np.nonzero(bande.mean(axis=0) >= .5)[0]
    return float(min(1, (pleins[-1] + 1) / l)) if len(pleins) else 0.0


def _reunir(listes):
    """Une même barre peut être vue avec et sans bouclier : on garde la meilleure lecture."""
    out = []
    for c in sorted((c for l in listes for c in l), key=lambda c: -c[2]):
        if all(abs(c[0] - o[0]) > 45 or abs(c[1] - o[1]) > 14 for o in out):
            out.append(c)
    return out


def detecter(image, zone, lire=True, equipe=False, joueur=True):
    """`equipe` : 3 contre 3, avec des alliés et des boucliers. `joueur` : faux quand je suis éliminé."""
    m = masques(image, equipe)
    unites, haut_nom = [], 26 if equipe else 23
    nom_vert = lambda x, y: y > haut_nom and m["vert"][y - haut_nom:y - 11, max(0, x):x + 56].mean() > (.08 if equipe else .10)
    sortes = (False, True) if equipe else (False,)
    chercher = lambda couleur, moi: _reunir([candidats(m, couleur, moi, zone, bouclier=b) for b in sortes])
    pistes = [("mienne", "moi", c) for c in chercher("mienne", True)] if joueur else []
    if equipe:      # le décor a ses propres verts : mon nom est toujours écrit en vert
        pistes = [p for p in pistes if nom_vert(p[2][0], p[2][1])]
        pistes += [("bleue", "allie", c) for c in chercher("bleue", False)]
    pistes += [("rouge", "ennemi", c) for c in chercher("rouge", False)]
    if joueur and not any(q == "moi" and nom_vert(c[0], c[1]) for _, q, c in pistes):
        # presque mort, elle clignote en rouge comme celle d'un ennemi : seul le nom reste vert
        rouges = [c for c in chercher("rouge", True) if nom_vert(c[0], c[1])][:1]
        pistes = [p for p in pistes if not any(abs(p[2][0] - c[0]) < 12 and abs(p[2][1] - c[1]) < 6 for c in rouges)]
        pistes += [("rouge", "moi", c) for c in rouges]
    for couleur, genre, (x, y, note, bouclier) in pistes:
        moi = genre == "moi"
        l = largeur_barre(y, moi)
        cx = x + l / 2
        bande = np.s_[max(0, y - 24):max(0, y - 10), max(0, int(cx) - 28):int(cx) + 28]
        nom = m["bleue" if genre == "allie" else "rose"][bande]
        if genre == "ennemi" and not equipe and not (nom.size and nom.mean() > .055):
            genre = "caisse"
        if genre == "allie" and not (nom.size and nom.mean() > .04):
            continue
        haut = 66 if genre != "caisse" else 45
        u = Unite(genre, cx, y + 2, cx, y + haut, part=remplissage(m, couleur, x, y, l), note=note)
        u.extra["nom"] = 2. * nom_vert(x, y) if moi else round(float(nom.mean()) if nom.size else 0, 2)
        if equipe:
            u.extra["bouclier"] = bouclier
        if lire:
            u.vie, u.extra["sur"] = lire_vie(image, cx, y)
        unites.append(u)
    # la caméra me suit : à note égale, je suis près du milieu, pas sur un bouton vert du bord
    miens = sorted((u for u in unites if u.type == "moi"), key=lambda u: abs(u.x - 640) / 150 - u.note - u.extra["nom"])
    return miens[:1] + [u for u in unites if u.type != "moi"]

"""Trouve les barres de vie, donc les unités : le joueur, les ennemis et les caisses.

La barre de vie est l'élément le plus stable du jeu : même forme pour tous les Brawlers.
On n'a donc pas besoin de connaître un Brawler pour le voir.
"""
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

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


NOIR, CONTRASTE = 130, .7      # à deux équipes seulement ; réglés sur les vidéos h et i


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
        vert=((t >= 44) & (t <= 66) & (s >= 105) & (v >= 165)).astype(f),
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
    m["aires"] = {c: _aires(m[c]) for c in ("mienne", "rouge", "bleue", "blanc", "sombre")}
    return m


BOUCLIER = 8          # largeur, au début de la barre, cachée par le petit bouclier des modes à deux équipes


def candidats(m, couleur, moi, zone, seuil=2.1):
    """Coin gauche plein, chiffres blancs cernés de noir au-dessus, bord net à gauche."""
    aire = m["aires"]
    moy = lambda c, x, y, l, h: _moyenne(aire[c], x, y, l, h)
    a = aire[couleur]
    # d'abord les endroits assez pleins, puis tout le reste seulement là
    y, x = np.nonzero(a[4:, 6:] - a[:-4, 6:] - a[4:, :-6] + a[:-4, :-6] >= 18)
    dedans = (x >= zone[0]) & (x < zone[1] - 12) & (y >= 10)
    x, y = x[dedans], y[dedans]
    dx, dy = 17 if moi else 13, 9
    chiffres = np.minimum(moy("blanc", x + dx, y - dy, 26, 8) / .33, 1) * np.minimum(moy("sombre", x + dx - 2, y - dy - 1, 30, 10) / .25, 1)
    garde = chiffres >= .45
    x, y, chiffres = x[garde], y[garde], chiffres[garde]
    points = (moy(couleur, x, y, 6, 4) + chiffres + .5 * (1 - moy(couleur, x - 4, y, 3, 4))
              + .3 * np.minimum(moy("sombre", x, y + 5, 6, 2) / .5, 1))
    trouves = []
    while len(trouves) < 14:
        if not len(points) or points.max() < seuil:
            break
        k = np.lexsort((x, y, -points))[0]
        trouves.append((int(x[k]), int(y[k]), float(points[k])))
        loin = (abs(y - y[k]) > 14) | (abs(x - x[k]) > 45)
        x, y, points = x[loin], y[loin], points[loin]
    return trouves


BARRE_H, BARRE_L = 36, 72        # l'étiquette entière : pseudo, nombre et barre


def etiquette(image, x, y):
    """L'étiquette dont la barre commence au point (x, y). Ce qui dépasse de l'écran est noir."""
    x0, y0 = int(round(x)) - 10, int(round(y)) - 24
    b, d = image.shape[:2]
    if x0 < 0 or x0 + BARRE_L > d or y0 + BARRE_H > b or y0 < -20:
        return None
    if y0 >= 0:
        return image[y0:y0 + BARRE_H, x0:x0 + BARRE_L]
    vue = np.zeros((BARRE_H, BARRE_L, 3), np.uint8)
    vue[-y0:] = image[:y0 + BARRE_H, x0:x0 + BARRE_L]
    return vue


CAMPS = (None, "ennemi", "allie", "moi")
POSSIBLES = dict(rouge=(1, 3), bleue=(2,), mienne=(3,))       # ma barre rougit quand je suis presque éliminé
CERTITUDE, AVANT, COINS = .7, 1.2, 45     # du réseau ; du tri rapide qui lui propose des endroits ; nombre d'endroits par couleur


@lru_cache(1)
def _lecteur_barre():
    import onnxruntime as ort
    o = ort.SessionOptions()
    o.intra_op_num_threads = 1
    return ort.InferenceSession(str(Path(__file__).parent / "lecteur_barre.onnx"), o)


def verifier(image, coins):
    """Pour chaque coin de barre, la certitude de chaque réponse : rien, ennemi, allié, moi."""
    vues = [etiquette(image, x, y) for x, y in coins]
    p = np.tile(np.float32([1, 0, 0, 0]), (len(coins), 1))
    k = [i for i, v in enumerate(vues) if v is not None]
    if k:
        p[k] = _lecteur_barre().run(None, {"x": np.stack([vues[i] for i in k]).transpose(0, 3, 1, 2).astype(np.float32) / 255})[0]
    return p


def proposer(m, couleur, zone):
    """Beaucoup d'endroits où une barre pourrait commencer : coin coloré, un peu de blanc cerné de sombre au-dessus."""
    aire = m["aires"]
    moy = lambda c, x, y, l, h: _moyenne(aire[c], x, y, l, h)
    a = aire[couleur]
    y, x = np.nonzero(a[4:, 6:] - a[:-4, 6:] - a[4:, :-6] + a[:-4, :-6] >= 12)
    dedans = (x >= zone[0]) & (x < zone[1] - 12) & (y >= 8)
    x, y = x[dedans], y[dedans]
    dx = 17 if couleur == "mienne" else 13
    chiffres = np.minimum(moy("blanc", x + dx, y - 9, 26, 8) / .33, 1) * np.minimum(moy("sombre", x + dx - 2, y - 10, 30, 10) / .25, 1)
    garde = chiffres >= .15
    x, y, chiffres = x[garde], y[garde], chiffres[garde]
    points = moy(couleur, x, y, 6, 4) + chiffres + .5 * (1 - moy(couleur, x - 4, y, 3, 4))
    out = []
    while len(points) and len(out) < COINS and points.max() >= AVANT:
        k = int(points.argmax())
        out.append((int(x[k]), int(y[k]), float(points[k])))
        loin = (abs(y - y[k]) > 4) | (abs(x - x[k]) > 7)
        x, y, points = x[loin], y[loin], points[loin]
    return out


def etiquettes(image, m, zone):
    """Les étiquettes reconnues par le réseau : (camp, couleur, x, y, certitude)."""
    coins = [(x + d, y, c, q) for c in ("rouge", "bleue", "mienne") for x, y, q in proposer(m, c, zone) for d in (0, -BOUCLIER)]
    out = []
    p = verifier(image, [c[:2] for c in coins])
    for k in sorted(range(len(coins)), key=lambda k: (-round(float(max(p[k, c] for c in POSSIBLES[coins[k][2]])), 2), -coins[k][3])):
        x, y, couleur, _ = coins[k]
        possibles = POSSIBLES[couleur]
        sur, camp = max((float(p[k, c]), CAMPS[c]) for c in possibles)
        if sur >= CERTITUDE and all(abs(x - o[2]) > (45 if camp == o[0] else 14) or abs(y - o[3]) > (14 if camp == o[0] else 8) for o in out):
            out.append((camp, couleur, x, y, sur))
    return out


def remplissage(m, couleur, x, y, l):
    bande = m[couleur][y + 1:y + 4, x:x + round(l)]
    if bande.size == 0:
        return None
    pleins = np.nonzero(bande.mean(axis=0) >= .5)[0]
    return float(min(1, (pleins[-1] + 1) / l)) if len(pleins) else 0.0


def detecter(image, zone, lire=True, equipe=False, joueur=True):
    """`equipe` : deux équipes, avec des alliés et des boucliers. `joueur` : faux quand je suis éliminé."""
    m = masques(image, equipe)
    unites = _des_equipes(image, m, zone, joueur) if equipe else _des_solitaires(m, zone, joueur)
    if lire:
        for u in unites:
            u.vie, u.extra["sur"] = lire_vie(image, u.x, u.y - 2)
    # la caméra me suit : à note égale, je suis près du milieu, pas sur un bouton vert du bord
    miens = sorted((u for u in unites if u.type == "moi"), key=lambda u: abs(u.x - 640) / 150 - u.note - u.extra["nom"])
    return miens[:1] + [u for u in unites if u.type != "moi"]


def _des_equipes(image, m, zone, joueur):
    unites = []
    for genre, couleur, x, y, sur in etiquettes(image, m, zone):
        if genre == "moi" and not joueur:
            continue
        l = largeur_barre(y, genre == "moi")
        u = Unite(genre, x + l / 2, y + 2, x + l / 2, y + 66, part=remplissage(m, couleur, x, y, l), note=2 + sur)
        u.extra["nom"] = 2. * (genre == "moi")
        unites.append(u)
    return unites


def _des_solitaires(m, zone, joueur):
    nom_vert = lambda x, y: y > 23 and m["vert"][y - 23:y - 11, max(0, x):x + 56].mean() > .10
    pistes = [("mienne", "moi", c) for c in candidats(m, "mienne", True, zone)] if joueur else []
    pistes += [("rouge", "ennemi", c) for c in candidats(m, "rouge", False, zone)]
    if joueur and not any(q == "moi" and nom_vert(c[0], c[1]) for _, q, c in pistes):
        # presque mort, elle clignote en rouge comme celle d'un ennemi : seul le nom reste vert
        rouges = [c for c in candidats(m, "rouge", True, zone) if nom_vert(c[0], c[1])][:1]
        pistes = [p for p in pistes if not any(abs(p[2][0] - c[0]) < 12 and abs(p[2][1] - c[1]) < 6 for c in rouges)]
        pistes += [("rouge", "moi", c) for c in rouges]
    unites = []
    for couleur, genre, (x, y, note) in pistes:
        moi = genre == "moi"
        l = largeur_barre(y, moi)
        cx = x + l / 2
        nom = m["rose"][max(0, y - 24):max(0, y - 10), max(0, int(cx) - 28):int(cx) + 28]
        if genre == "ennemi" and not (nom.size and nom.mean() > .055):
            genre = "caisse"
        u = Unite(genre, cx, y + 2, cx, y + (66 if genre != "caisse" else 45), part=remplissage(m, couleur, x, y, l), note=note)
        u.extra["nom"] = 2. * nom_vert(x, y) if moi else round(float(nom.mean()) if nom.size else 0, 2)
        unites.append(u)
    return unites

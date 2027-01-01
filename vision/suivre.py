"""Suit les unités d'une image à l'autre et les place sur la carte, en cases.

La caméra bouge avec le joueur : on mesure d'abord son mouvement sur le décor, puis on
l'enlève. Une unité immobile garde donc la même position sur la carte.
"""
from collections import Counter
from dataclasses import dataclass, field

import cv2
import numpy as np

import interface
from detecter import detecter

# Perspective mesurée sur la première vidéo (1280 x 592).
PENTE = .00033        # agrandissement par pixel vers le bas
MILIEU = (640., 296.)
CASE_X, CASE_Y = 42.2, 34.5   # taille d'une case au milieu de l'écran


def vers_sol(x, y):
    s = 1 + PENTE * (np.asarray(y, float) - MILIEU[1])
    return (np.asarray(x, float) - MILIEU[0]) / s / CASE_X, -1 / (s * PENTE * CASE_Y)


def vers_ecran(X, Y):
    s = -1 / (np.asarray(Y, float) * PENTE * CASE_Y)
    return np.asarray(X, float) * CASE_X * s + MILIEU[0], MILIEU[1] + (s - 1) / PENTE


class Camera:
    """Position de la caméra sur la carte, en cases depuis le début du suivi."""

    def __init__(self, zone):
        self.zone, self.avant, self.pos, self.points = zone, None, np.zeros(2), 0

    def decor(self, forme):
        """Tout sauf l'interface et le joueur, qui bougent autrement que le décor."""
        m = np.full(forme, 255, np.uint8)
        m[:, :self.zone[0] + 10] = 0
        m[:, self.zone[1] - 12:] = 0
        for x0, y0, x1, y1 in ((0, 0, 420, 145), (780, 370, 1167, 592), (1075, 190, 1167, 270), (0, 370, 335, 592), (555, 165, 735, 350)):
            m[y0:y1, x0:x1] = 0
        return m

    def deplacement(self, avant, gris):
        """De combien de cases la caméra a bougé entre deux images grises, et avec combien de repères."""
        p = cv2.goodFeaturesToTrack(avant, 250, .01, 12, mask=self.decor(gris.shape))
        if p is None or len(p) < 12:
            return None, 0
        q, ok, _ = cv2.calcOpticalFlowPyrLK(avant, gris, p, None, winSize=(21, 21))
        bon = ok.ravel() == 1
        a, b = p.reshape(-1, 2)[bon], q.reshape(-1, 2)[bon]
        if not len(a):
            return None, 0
        d = np.stack(vers_sol(*a.T), 1) - np.stack(vers_sol(*b.T), 1)
        proche = np.abs(d - np.median(d, axis=0)).max(axis=1) < .06
        n = int(proche.sum())
        return (d[proche].mean(axis=0) if n >= 8 else None), n

    def suivre(self, image, mesure=None):
        """`mesure` : le résultat de `deplacement`, quand un autre processus l'a déjà calculé."""
        if mesure is None:
            gris = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            mesure = (None, 0) if self.avant is None else self.deplacement(self.avant, gris)
            self.avant = gris
        d, self.points = mesure
        if d is not None:
            self.pos = self.pos + d
        return self.pos

    def carte(self, x, y):
        X, Y = vers_sol(x, y)
        return np.array([X, Y]) + self.pos

    def ecran(self, p):
        return vers_ecran(p[0] - self.pos[0], p[1] - self.pos[1])


@dataclass
class Piste:
    id: int
    types: Counter = field(default_factory=Counter)
    pos: np.ndarray = None
    vit: np.ndarray = field(default_factory=lambda: np.zeros(2))
    dernier: int = 0
    vus: dict = field(default_factory=dict)     # numéro d'image -> mesure
    noms: list = field(default_factory=list)    # pseudos lus : en mémoire seulement
    plaque: np.ndarray = None
    barre_vue: int = 0                          # dernière image où la barre elle-même a été reconnue

    @property
    def type(self):
        return self.types.most_common(1)[0][0]


def _plaque(image, x, y):
    """Le pseudo au-dessus de la barre : il ne clignote pas quand l'unité est touchée."""
    x, y = int(round(x)), int(round(y))
    if y < 24 or x < 32:
        return None
    b = image[y - 24:y - 10, x - 30:x + 30]
    return cv2.cvtColor(b, cv2.COLOR_BGR2GRAY) if b.shape[:2] == (14, 60) else None


def _retrouver(image, piste, x, y, rayon=18, seuil=.62):
    """Cherche la plaque d'une unité dont la barre n'est plus reconnaissable."""
    if piste.plaque is None:
        return None
    x0, y0 = int(round(x)) - 30 - rayon, int(round(y)) - 24 - rayon
    bout = image[max(0, y0):y0 + 14 + 2 * rayon, max(0, x0):x0 + 60 + 2 * rayon]
    if bout.shape[0] < 16 or bout.shape[1] < 62:
        return None
    r = cv2.matchTemplate(cv2.cvtColor(bout, cv2.COLOR_BGR2GRAY), piste.plaque, cv2.TM_CCOEFF_NORMED)
    _, note, _, (dx, dy) = cv2.minMaxLoc(r)
    return (max(0, x0) + dx + 30, max(0, y0) + dy + 24, note) if note >= seuil else None


def _immobile(p):
    xy = np.array([m["pos"] for m in p.vus.values()])
    ecart = np.abs(xy - np.median(xy, axis=0)).max(axis=1)
    return len(xy) >= 8 and np.quantile(ecart, .75) < .35


class Suivi:
    def __init__(self, zone, cadence, equipe=False):
        self.zone, self.dt, self.equipe = zone, 1 / cadence, equipe
        self.camera, self.pistes, self.finies = Camera(zone), [], []
        self.n = 0

    def _mesure(self, piste, u, barre, mode, image):
        p = self.camera.carte(u["pieds"][0], u["pieds"][1])
        ecart = max(1, self.n - piste.dernier) if piste.pos is not None else 1
        if piste.pos is not None:
            piste.vit = .6 * piste.vit + .4 * np.clip((p - piste.pos) / ecart, -.5, .5)
        piste.pos, piste.dernier = p, self.n
        piste.vus[self.n] = dict(pos=p, barre=barre, pieds=u["pieds"], vie=u["vie"], sur=u["sur"], part=u["part"], mode=mode,
                                   vue=interface.vignette(image, *barre))

    def image(self, image, trouves=None, mesure=None):
        self.n += 1
        self.camera.suivre(image, mesure)
        trouves = detecter(image, self.zone, equipe=self.equipe) if trouves is None else trouves
        trouves = [u for u in trouves if u.vie is not None or u.note > 2.65]
        paires = []
        for i, p in enumerate(self.pistes):
            attente = self.n - p.dernier
            prevu = p.pos + p.vit * min(attente, 8)
            for j, u in enumerate(trouves):
                if (u.type == "moi") != (p.type == "moi") or (u.type == "allie") != (p.type == "allie"):
                    continue
                d = float(np.hypot(*(self.camera.carte(u.pieds_x, u.pieds_y) - prevu)))
                if p.type == "moi" and attente > 6 and (self.equipe or abs(u.x - 640) < 170) and u.extra["nom"]:
                    d = min(d, 1.)      # je suis le seul au nom vert : c'est forcément moi, même après une nouvelle manche
                if d < (.5 if p.type == "caisse" else .7 + .12 * min(attente, 12)):   # une caisse ne bouge pas
                    paires.append((d + .3 * (u.type != p.type), i, j))
        pris_p, pris_u = set(), set()
        for d, i, j in sorted(paires):
            if i in pris_p or j in pris_u:
                continue
            pris_p.add(i); pris_u.add(j)
            self._voir(self.pistes[i], trouves[j], image)
        for i, p in enumerate(self.pistes):
            if i in pris_p or p.type == "caisse" or self.n - p.dernier > 20:
                continue
            if self.n - p.barre_vue > (.8 if p.type != "moi" else 2.5 if self.equipe else 1e9) / self.dt:     # on ne suit plus qu'un bout de décor
                continue
            haut = 68 if p.type == "moi" else 66
            x, y = self.camera.ecran(p.pos + p.vit * min(self.n - p.dernier, 8))
            r = _retrouver(image, p, float(x), float(y) - haut, *((14, .45) if p.type == "moi" else ()))
            if r is None or any(abs(r[0] - u.x) < 20 and abs(r[1] - u.y + 2) < 9 for u in trouves):
                continue
            vie, sur = interface.lire_vie(image, r[0], r[1])
            self._mesure(p, dict(pieds=(r[0], r[1] + haut), vie=vie, sur=sur, part=None), (r[0], r[1]), "plaque", image)
        for j, u in enumerate(trouves):
            # une nouvelle unité doit avoir des points de vie lisibles
            if j not in pris_u and u.vie is not None and u.note > 2.4 and (
                    u.extra["sur"] >= .5 or (u.type in ("ennemi", "allie") and u.note > 2.65)):
                if u.type == "moi" and any(p.type == "moi" for p in self.pistes):
                    continue
                p = Piste(id=len(self.pistes) + len(self.finies) + 1)
                self.pistes.append(p)
                self._voir(p, u, image)
        limite = round(1.2 / self.dt)
        self.finies += [p for p in self.pistes if self.n - p.dernier > limite and p.type != "moi"]
        self.pistes = [p for p in self.pistes if self.n - p.dernier <= limite or p.type == "moi"]

    def _voir(self, p, u, image):
        barre = (u.x, u.y - 2)
        p.types[u.type] += 1
        haut = 68 if u.type == "moi" else u.pieds_y - barre[1]
        self._mesure(p, dict(pieds=(u.x, barre[1] + haut), vie=u.vie, sur=u.extra["sur"], part=u.part), barre, "barre", image)
        p.barre_vue = self.n
        m = p.vus[self.n]
        if u.type == "caisse":
            return
        if u.note > 2.55:
            pl = _plaque(image, *barre)
            p.plaque = pl if pl is not None else p.plaque
        if len(p.vus) % 5 == 1:
            m["cubes"] = interface.lire_cubes(image, *barre, moi=u.type == "moi")
            if u.type == "ennemi" and len(p.noms) < 12:
                p.noms.append(interface.lire_nom(image, *barre))
        if u.type == "moi" and u.note > 2.5:    # cachée par une explosion, la barre semblerait vide
            m["munitions"] = interface.munitions(image, *barre)

    def pistes_sures(self, minimum=4):
        """Les pistes assez vues. Une « caisse » qui se déplace n'en est pas une."""
        sures = [p for p in self.finies + self.pistes if len(p.vus) >= minimum]
        sures = [p for p in sures if any((m["vie"] or 0) >= 100 for m in p.vus.values())]
        sures = [p for p in sures if sum(m["mode"] == "barre" for m in p.vus.values()) >= .25 * len(p.vus)]
        return [p for p in sures if p.type != "caisse" or _immobile(p)]


def combler(vus, maximum=15):
    """Trou d'une demi-seconde au plus, avant et après lesquels l'unité est vue : on relie les deux
    positions. Ces mesures portent le mode « estime » : elles ne sont pas lues dans l'image."""
    ns = sorted(vus)
    out = dict(vus)
    for a, b in zip(ns, ns[1:]):
        if 1 < b - a <= maximum:
            for n in range(a + 1, b):
                f = (n - a) / (b - a)
                m = {c: tuple((1 - f) * np.array(vus[a][c]) + f * np.array(vus[b][c])) for c in ("pos", "barre", "pieds")}
                out[n] = m | dict(vie=None, sur=0, part=None, mode="estime")
    return out


def lisser_vie(vus, changement=3.5):
    """Les points de vie restent les mêmes puis changent d'un coup : on cherche la suite de
    paliers qui explique le mieux toutes les lectures. Une lecture fausse isolée est écartée,
    car un nouveau palier « coûte » plus cher qu'une erreur de lecture."""
    ns = sorted(vus)
    lus = [(n, vus[n]["vie"], vus[n]["part"], vus[n]["sur"]) for n in ns if vus[n]["vie"]]
    # « 45 » au lieu de « 4500 » (bouton par-dessus), « 42821 » au lieu de « 4282 » (éclat à côté) :
    # quand un nombre en contient un autre, on garde celui qui est lu le plus souvent
    def tronque(n, v):
        proches = Counter(w for k, w, _, _ in lus if abs(k - n) <= 45)
        return any(w != v and (str(v) in str(w) or str(w) in str(v)) and proches[w] > proches[v] for w in proches)
    lus = [l for l in lus if not tronque(l[0], l[1])]
    bons = {n for n, _, _, _ in lus}
    valeurs = sorted({v for _, v, _, _ in lus})
    if not valeurs:
        return {n: None for n in ns}
    valeurs = np.array(valeurs)
    cout = np.zeros(len(valeurs))
    retour = []
    for n in ns:
        m = vus[n]
        d = np.zeros(len(valeurs))
        if n in bons:
            d += (valeurs != m["vie"]) * (.4 + m["sur"])
        if m["part"]:   # longueur de la barre : écarte 9074 quand la barre est au tiers
            r = [v / p for k, v, p, _ in lus if p and p > .25 and abs(k - n) <= 45]
            if len(r) >= 5:
                d += .8 * (np.abs(valeurs - m["part"] * np.median(r)) > .15 * np.median(r))
        if m.get("vue") is not None:   # arbitre entre les nombres lus à peu près au même moment
            proches = {v for k, v, _, _ in lus if abs(k - n) <= 30}
            r = np.array([interface.ressemblance(m["vue"], int(v)) if v in proches else -1. for v in valeurs])
            if r.max() > .6:
                d += np.minimum(1, 35 * (r.max() - r))
        k = int(cout.argmin())
        venir = np.where(cout[k] + changement < cout, k, np.arange(len(valeurs)))
        cout = np.minimum(cout, cout[k] + changement) + d
        retour.append(venir)
    k, sortie = int(cout.argmin()), {}
    for n, venir in zip(reversed(ns), reversed(retour)):
        sortie[n] = int(valeurs[k])
        k = int(venir[k])
    return sortie


def lisser_cubes(vus, rayon=25):
    """Vote entre les lectures voisines. On ne perd jamais de cube avant de mourir."""
    lus = [(n, m["cubes"]) for n, m in sorted(vus.items()) if m.get("cubes") is not None]
    out, garde = {}, None
    for n in sorted(vus):
        proches = [v for k, v in sorted(lus, key=lambda t: abs(t[0] - n))[:5] if abs(k - n) <= rayon]
        sur = any(abs(k - n) <= 6 for k, _ in lus)
        garde = Counter(proches).most_common(1)[0][0] if proches and (sur or garde is not None) else garde
        out[n] = garde
    plafond = None
    for n in sorted(vus, reverse=True):
        if out[n] is not None:
            out[n] = plafond = out[n] if plafond is None else min(out[n], plafond)
    return out

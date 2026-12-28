"""Entraîne le petit réseau qui reconnaît sol, murs, eau et buissons sur la carte vue de dessus :
python3 lecteur_terrain.py sortie.onnx --cartes carte1.npz ... [--essai carte.npz ...]

Chaque décor du jeu a ses couleurs. Pour que le réseau retienne les formes et non les couleurs, chaque
famille de cases est recolorée au hasard, et des cartes entières sont dessinées ou recomposées.
Un fichier de carte : vue (24 pixels par case), poids, verite (une lettre par case, « ? » si inconnue).
"""
import argparse
import multiprocessing
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
from terrain import CLASSES, FIN, HAUTEUR, entree  # noqa: E402

N = 20                                    # cases de côté d'un exemple
E = round(FIN * HAUTEUR)
alea = np.random.default_rng(0)


def charger(f):
    z = np.load(f)
    v = z["vue"]
    petit = cv2.resize(v, None, fx=FIN / 24, fy=FIN / 24, interpolation=cv2.INTER_AREA)
    vu = cv2.resize((z["poids"] > 1).astype(np.uint8), petit.shape[1::-1], interpolation=cv2.INTER_NEAREST) > 0
    return petit, vu, z["verite"]


def regions(v):
    """Classe de chaque pixel, en tenant compte de la hauteur des murs et des buissons."""
    h, l = v.shape
    r = np.zeros((h * FIN, l * FIN), np.uint8)
    for j, i in zip(*np.nonzero(v == "~")):
        r[j * FIN + E:(j + 1) * FIN + E, i * FIN:(i + 1) * FIN] = 2
    for j, i in zip(*np.nonzero((v == "#") | (v == "b"))):
        r[j * FIN:(j + 1) * FIN + E, i * FIN:(i + 1) * FIN] = 1 if v[j, i] == "#" else 3
    return r


def teinter(bgr, dt, s, v, dv):
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[..., 0] = (hsv[..., 0] + dt) % 180
    hsv[..., 1] = np.clip(hsv[..., 1] * s, 0, 255)
    hsv[..., 2] = np.clip(hsv[..., 2] * v + dv, 0, 255)
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)


def teinte_au_hasard():
    return alea.uniform(0, 180), alea.uniform(.4, 1.3), alea.uniform(.55, 1.2), alea.uniform(-20, 50)


def couleur(clair=(50, 255), vif=(20, 255)):
    c = np.uint8([[[alea.integers(180), alea.integers(*vif), alea.integers(*clair)]]])
    return cv2.cvtColor(c, cv2.COLOR_HSV2BGR)[0, 0].astype(float)


def reelle(cartes):
    """Un morceau de vraie carte, chaque famille recolorée à part."""
    petit, vu, v = cartes[alea.integers(len(cartes))]
    ys, xs = np.nonzero(v != "?")
    k = alea.integers(len(ys))
    j, i = (int(np.clip(c - alea.integers(3, N - 3), 0, len(v) - N)) for c in (ys[k], xs[k]))
    v = v[j:j + N, i:i + N]
    p, w = (z[j * FIN:(j + N) * FIN, i * FIN:(i + N) * FIN] for z in (petit, vu))
    if alea.random() < .85:
        r, out = regions(v), p.copy()
        commun = teinte_au_hasard()
        for c in range(4):
            t = teinte_au_hasard() if c else commun
            out[r == c] = teinter(p, *t)[r == c]
        p = out
    return p, w, v


def rectangles(v, lettre, combien, grand):
    for _ in range(combien):
        h, l = (int(alea.integers(1, grand + 1)) for _ in range(2))
        if alea.random() < .5:
            h, l = (h, min(l, 2)) if alea.random() < .5 else (min(h, 2), l)
        j, i = alea.integers(0, N - 1, 2)
        v[j:j + h, i:i + l] = lettre


def dessinee(briques):
    """Une carte inventée. Murs et buissons : dessinés, ou repris d'une vraie carte puis recolorés."""
    v = np.full((N, N), ".", "<U1")
    for lettre in alea.permutation(list("~~#bb##")):
        rectangles(v, lettre, int(alea.integers(1, 5)), 6 if lettre != "~" else 7)
    if alea.random() < .5:
        v = np.where(np.arange(N) < N // 2, v, v[:, ::-1])
    t = N * FIN
    sol = couleur((40, 235), (0, 220))
    p = np.ones((t, t, 3)) * sol
    grain = cv2.resize(alea.normal(0, 1, (N, N)).astype(np.float32), (t, t), interpolation=cv2.INTER_CUBIC)
    p += grain[..., None] * alea.uniform(0, 8)
    if alea.random() < .3:                # sol en damier
        d = (np.add.outer(np.arange(t) // FIN, np.arange(t) // FIN) % 2)[..., None]
        p += d * alea.uniform(-14, 14)
    if alea.random() < .35:               # sable, herbe rase, planches
        g = cv2.GaussianBlur(alea.normal(0, 1, (t, t)).astype(np.float32), (0, 0), sigmaX=alea.uniform(.4, 5), sigmaY=alea.uniform(.4, 2))
        p += (g / g.std() * alea.uniform(1, 6))[..., None]
    for _ in range(alea.integers(0, 40) if alea.random() < .3 else 0):    # brindilles, cailloux
        x, y = alea.integers(2, t - 2, 2)
        cv2.circle(p, (int(x), int(y)), int(alea.integers(0, 3)), _eclat(sol, alea.uniform(.7, 1.35)), -1)
    for _ in range(alea.integers(0, 8)):  # dalles, fissures
        q = alea.integers(0, t, 2) + alea.integers(-30, 30, (int(alea.integers(3, 6)), 2))
        c = np.clip(sol * alea.uniform(.75, 1.25) + alea.uniform(-12, 12, 3), 0, 255)
        if alea.random() < .6:
            cv2.fillPoly(p, [cv2.convexHull(q.astype(np.int32))], c.tolist())
        else:
            cv2.polylines(p, [q.astype(np.int32)], False, c.tolist(), 1)
    # eau : plate, unie, souvent bordée
    m = np.zeros((t, t), np.uint8)
    for j, i in zip(*np.nonzero(v == "~")):
        m[j * FIN + E:(j + 1) * FIN + E, i * FIN:(i + 1) * FIN] = 1
    r = int(alea.integers(1, 9))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (r, r)))
    if alea.random() < .8:
        p[cv2.dilate(m, np.ones((3, 3), np.uint8)) > 0] = couleur((60, 255))
    eau = couleur((110, 255), (90, 255))
    p[m > 0] = eau + grain[m > 0][:, None] * alea.uniform(0, 5)
    for _ in range(alea.integers(0, 14) * int(m.any())):    # reflets, remous
        ys, xs = np.nonzero(m)
        k = alea.integers(len(ys))
        q = np.zeros((t, t), np.uint8)
        cv2.ellipse(q, (int(xs[k]), int(ys[k])), (int(alea.integers(1, 9)), int(alea.integers(1, 4))), 0, 0, 360, 1, -1 if alea.random() < .5 else 1)
        p[(q & m) > 0] = np.clip(eau * alea.uniform(.85, 1.2), 0, 255)
    dans = m - cv2.erode(m, np.ones((3, 3), np.uint8))
    if alea.random() < .6:
        p[dans > 0] = np.clip(eau * alea.uniform(.7, 1.35), 0, 255)
    # murs et buissons, du fond vers l'avant
    ombre = alea.uniform(.5, .9)
    styles = {l: [_style(l, briques) for _ in range(alea.integers(1, 4))] for l in "#b"}
    choix = cv2.resize(alea.integers(0, 6, (N // 4, N // 4)).astype(np.uint8), (N, N), interpolation=cv2.INTER_NEAREST)
    for j in range(N):
        for i in range(N):
            if v[j, i] in "#b":
                y, x = j * FIN, i * FIN
                p[y + E:y + FIN + E + 4, max(0, x - 3):x + FIN] *= ombre
        for i in range(N):
            if v[j, i] in "#b":
                s = styles[v[j, i]]
                haut, masque = s[choix[j, i] % len(s)](v, j, i)
                y, x = j * FIN, i * FIN
                h = min(len(haut), t - y)
                z = p[y:y + h, x:x + FIN]
                z[masque[:h]] = haut[:h][masque[:h]]
    p = np.ascontiguousarray(p)
    if alea.random() < .2:
        palmes(p, v)
    return np.clip(p, 0, 255).astype(np.uint8), np.ones((t, t), bool), v


def _eclat(c, k):
    return np.clip(np.asarray(c, float) * k, 0, 255).tolist()


def _feuillage(base):
    """Une grande plaque de végétation dessinée du fond vers l'avant ; on y découpe les cases."""
    t = 6 * FIN
    b = np.ones((t, t, 3)) * base
    sorte, ton, grand = alea.integers(4), alea.uniform(.1, .4), alea.uniform(.6, 1.6)
    degrade = alea.uniform(-.35, .35)
    lignes = np.arange(-6, t + 8, max(2, int(3 * grand)))
    for y in lignes:
        for x in range(-4, t + 4, max(2, int((2 + 2 * (sorte == 3)) * grand))):
            x, k = x + alea.integers(-1, 2), 1 + alea.uniform(-ton, ton)
            l = max(3, int(alea.uniform(4, 8) * grand))
            c = _eclat(base, k)
            if sorte == 0:                # brins d'herbe
                q = [[x - 1, y + l], [x + 2, y + l], [x + alea.integers(-1, 2), y]]
                cv2.fillPoly(b, [np.array(q, np.int32)], c)
            elif sorte == 1:              # plumes, écailles : claires d'un bout, sombres de l'autre
                cv2.ellipse(b, (int(x), int(y)), (max(1, l // 3), max(2, l // 2)), int(alea.integers(-25, 25)), 0, 360, c, -1)
                cv2.ellipse(b, (int(x), int(y) - l // 3), (1, max(1, l // 4)), 0, 0, 360, _eclat(base, k * (1 + ton)), -1)
            elif sorte == 2:              # traits verticaux
                cv2.line(b, (int(x), int(y)), (int(x), int(y) + l), c, 1)
            else:                         # touffes rondes
                r = max(2, int(l * .6))
                cv2.circle(b, (int(x), int(y)), r, _eclat(base, k * (1 - ton)), -1)
                cv2.circle(b, (int(x), int(y) - 1), max(1, r - 1), c, -1)
    if abs(degrade) > .1:                 # chaque rangée plus claire en haut ou en bas
        b *= 1 + degrade * ((np.arange(t) % FIN) / FIN - .5)[:, None, None]
    return np.clip(b, 0, 255)


def _style(lettre, briques):
    """Rend une fonction qui dessine la case (haut + face avant)."""
    H = FIN + E
    plein = np.ones((H, FIN), bool)
    if briques[lettre] and alea.random() < .35:
        lot, tt = briques[lettre], teinte_au_hasard()
        k = np.clip(alea.integers(len(lot)) + alea.integers(-4, 5, 3), 0, len(lot) - 1)   # voisines, donc du même décor
        vues = [teinter(lot[q], *tt).astype(float) for q in k]
        return lambda v, j, i: (vues[(i * 7 + j * 3) % 3], plein)
    if lettre == "b":
        base = couleur((60, 255), (0, 255))
        herbe, bas, frange = _feuillage(base), alea.uniform(.45, 1.3), int(alea.integers(2, 6))
        pointe, bouts = alea.uniform(.9, 1.35), couleur((60, 255)) if alea.random() < .3 else base

        def buisson(v, j, i):
            y, x = j % 4 * FIN, i % 6 * FIN
            b, m = herbe[y:y + H, x:x + FIN].copy(), plein.copy()
            if j == 0 or v[j - 1, i] != "b":
                b[:3] *= pointe
                m[np.arange(H)[:, None] < alea.integers(0, 4, FIN)] = False
            if j + 1 < N and v[j + 1, i] != "b":
                b[-frange:] = (.5 * b[-frange:] + .5 * np.asarray(bouts)) * bas
                m[np.arange(H)[:, None] >= H - alea.integers(0, 4, FIN)] = False
            for di, cote in ((-1, np.arange(FIN)), (1, np.arange(FIN)[::-1])):
                if not 0 <= i + di < N or v[j, i + di] != "b":
                    m[cote[None] < alea.integers(0, 2, H)[:, None]] = False
            return np.clip(b, 0, 255), m
        return buisson
    dessus, forme = couleur((60, 255), (0, 255)), alea.random()
    face = np.clip(dessus * alea.uniform(.3, .85) if alea.random() < .7 else couleur((30, 200)), 0, 255)
    trait, marge, seul = alea.uniform(.7, 1.4), int(alea.integers(0, 2)), alea.random() < .5
    if forme < .2:                        # tonneau, vase, cactus, rocher : un objet étroit
        r, haut = int(alea.integers(3, 7)), int(alea.integers(-1, 4))

        def objet(v, j, i):
            b, m = np.zeros((H, FIN, 3)), np.zeros((H, FIN), np.uint8)
            cv2.rectangle(m, (FIN // 2 - r + 1, haut + r), (FIN // 2 + r - 1, H - 2), 1, -1)
            cv2.ellipse(m, (FIN // 2, haut + r), (r, r), 0, 0, 360, 2, -1)
            b[m == 1], b[m == 2] = face, dessus
            cv2.circle(b, (FIN // 2, haut + r), max(1, r - 2), _eclat(dessus, trait), 1)
            return b, m > 0
        return objet
    if forme < .3:                        # barrière : une poutre et des poteaux
        def barriere(v, j, i):
            b, m = np.zeros((H, FIN, 3)), np.zeros((H, FIN), np.uint8)
            cote = [0 <= i + d < N and v[j, i + d] == "#" for d in (-1, 1)]
            bas = j + 1 < N and v[j + 1, i] == "#"
            if any(cote) or not bas:
                cv2.rectangle(m, (0, 4), (FIN - 1, 4 + FIN // 2), 1, -1)
            else:
                cv2.rectangle(m, (3, 0), (FIN - 4, H - 1), 1, -1)
            b[m == 1] = face
            if not all(cote):
                cv2.rectangle(m, (2, 0), (FIN - 3, H - 2), 1, -1)
                cv2.rectangle(b, (2, 0), (FIN - 3, H - 2), _eclat(face, .8), -1)
                cv2.rectangle(b, (2, 0), (FIN - 3, FIN // 2), _eclat(dessus, 1), -1)
            return b, m > 0
        return barriere
    vert = _feuillage(dessus) if forme < .48 else None    # mur couvert de plantes : feuillage dessus, pierre devant
    motif = alea.integers(5)

    def bloc(v, j, i):
        b = np.ones((H, FIN, 3)) * dessus
        if vert is not None:
            y, x = j % 4 * FIN, i % 6 * FIN
            b[:FIN] = vert[y:y + FIN, x:x + FIN]
        b[FIN:] = face
        c = _eclat(dessus, trait)
        if motif == 1:                    # reflet, glace
            cv2.rectangle(b, (2, 2), (FIN - 3, FIN - 3), _eclat(dessus, 1.18), -1)
        elif motif == 2:                  # caisse
            cv2.line(b, (1, 1), (FIN - 2, FIN - 2), c, 2)
        elif motif == 3:                  # pierre inégale
            b[:FIN] += np.repeat(np.repeat(alea.normal(0, 7, (3, 3)), FIN // 3, 0), FIN // 3, 1)[..., None]
        if seul:
            cv2.rectangle(b, (marge, marge), (FIN - 1 - marge, FIN - 1), c, 1)
        else:
            for di, x in ((-1, 0), (1, FIN - 1)):
                if not 0 <= i + di < N or v[j, i + di] != "#":
                    b[:FIN, x] = c
            if j == 0 or v[j - 1, i] != "#":
                b[0] = c
        for _ in range(alea.integers(0, 3)):
            x, y = alea.integers(0, FIN - 3), alea.integers(FIN + 1, H - 2)
            cv2.rectangle(b, (int(x), int(y)), (int(x) + int(alea.integers(2, 6)), int(y) + 1), _eclat(face, 1.3), -1)
        return np.clip(b, 0, 255), plein
    return bloc


def palmes(p, v):
    """Des couronnes de palmier dépassent des murs, comme dans certains décors."""
    c = couleur((60, 230))
    for j, i in zip(*np.nonzero(v == "#")):
        if alea.random() < .3:
            x, y = i * FIN + FIN // 2, j * FIN + 3
            for a in np.arange(0, 360, 60) + alea.integers(0, 60):
                cv2.ellipse(p, (int(x + 5 * np.cos(np.radians(a))), int(y + 5 * np.sin(np.radians(a)))), (5, 3), float(a), 0, 360, _eclat(c, alea.uniform(.75, 1.15)), -1)


def briques_de(cartes):
    out = {"#": [], "b": []}
    for petit, vu, v in cartes:
        for j, i in zip(*np.nonzero((v == "#") | (v == "b"))):
            b = petit[j * FIN:(j + 1) * FIN + E, i * FIN:(i + 1) * FIN]
            if b.shape[0] == FIN + E and vu[j * FIN:(j + 1) * FIN + E, i * FIN:(i + 1) * FIN].all() and (j + 1 >= len(v) or v[j + 1, i] in ".?"):
                out[v[j, i]].append(b)
    return out


def exemple(cartes, briques):
    p, vu, v = reelle(cartes) if alea.random() < .35 else dessinee(briques)
    p = p.astype(np.float32)
    if alea.random() < .5:                # restes d'effets et de textes effacés à moitié
        for _ in range(alea.integers(1, 5)):
            x, y = alea.integers(0, N * FIN, 2)
            q = p.copy()
            cv2.circle(q, (int(x), int(y)), int(alea.integers(4, 26)), couleur().tolist(), -1 if alea.random() < .5 else 2)
            a = alea.uniform(.05, .35)
            p = p * (1 - a) + q * a
    if alea.random() < .3:
        p = p * (1 - (a := alea.uniform(.05, .3))) + couleur() * a
    if alea.random() < .5:
        p = cv2.GaussianBlur(p, (0, 0), alea.uniform(.3, .8))
    p = p * alea.uniform(.75, 1.15) + alea.normal(0, alea.uniform(0, 5), p.shape)
    if alea.random() < .4:                # bord de l'écran, boutons
        vu = vu.copy()
        x, y, a, b = alea.integers(0, N * FIN, 4)
        vu[min(y, b):max(y, b), min(x, a):max(x, a)] = False
    v = v.copy()
    ok = vu.reshape(N, FIN, N, FIN).mean((1, 3))
    v[:-1][(ok[:-1] < .95) | (ok[1:] < .6)] = "?"
    v[-1] = "?"
    p, vu = np.clip(p, 0, 255).astype(np.uint8)[..., alea.permutation(3)], vu
    if alea.random() < .5:
        p, vu, v = p[:, ::-1].copy(), vu[:, ::-1].copy(), v[:, ::-1]
    return entree(p, vu), np.array([[CLASSES.find(c) for c in l] for l in v], np.int8)


def lot(demande):
    global alea
    graine, n, fichiers = demande
    cv2.setNumThreads(1)
    alea = np.random.default_rng(graine)
    cartes = [charger(f) for f in fichiers]
    b = briques_de(cartes)
    x, y = zip(*(exemple(cartes, b) for _ in range(n)))
    return np.stack(x).astype(np.float16), np.stack(y)


COUCHES = ((7, 32, 5, 2, 2), (32, 48, 3, 2, 1), (48, 64, 3, 3, 0), (64, 64, 3, 1, 1), (64, 64, 3, 1, 1), (64, 4, 1, 1, 0))   # entrée, sortie, noyau, pas, bord
SAUTS = (3, 4)


def initial(cle):
    import jax
    k = jax.random.split(cle, len(COUCHES))
    p = {}
    for i, (a, b, t, _, _) in enumerate(COUCHES):
        p[f"c{i}"], p[f"b{i}"] = jax.random.normal(k[i], (b, a, t, t)) * np.sqrt(2 / (a * t * t)), jax.numpy.zeros(b)
    return p


def calcul(p, x):
    import jax
    for i, (_, _, t, pas, bord) in enumerate(COUCHES):
        y = jax.lax.conv_general_dilated(x, p[f"c{i}"], (pas, pas), [(bord, bord)] * 2, dimension_numbers=("NCHW", "OIHW", "NCHW"))
        y = y + p[f"b{i}"][None, :, None, None]
        x = y if i == len(COUCHES) - 1 else jax.nn.relu(y) + (x if i in SAUTS else 0)
    return x


def exporter(p, chemin):
    import onnx
    from onnx import TensorProto as T, helper as h, numpy_helper as nh
    n, x = [], "x"
    for i, (_, _, t, pas, bord) in enumerate(COUCHES):
        n.append(h.make_node("Conv", [x, f"c{i}", f"b{i}"], [f"v{i}"], kernel_shape=[t, t], strides=[pas, pas], pads=[bord] * 4))
        if i == len(COUCHES) - 1:
            n.append(h.make_node("Softmax", [f"v{i}"], ["y"], axis=1))
        else:
            n.append(h.make_node("Relu", [f"v{i}"], [f"r{i}"]))
            if i in SAUTS:
                n.append(h.make_node("Add", [f"r{i}", x], [f"s{i}"]))
            x = f"s{i}" if i in SAUTS else f"r{i}"
    g = h.make_graph(n, "terrain", [h.make_tensor_value_info("x", T.FLOAT, ["n", 7, "h", "l"])],
                     [h.make_tensor_value_info("y", T.FLOAT, ["n", 4, "j", "i"])], [nh.from_array(np.asarray(v, np.float32), k) for k, v in p.items()])
    m = h.make_model(g, opset_imports=[h.make_opsetid("", 13)], ir_version=8)
    onnx.checker.check_model(m)
    onnx.save(m, str(chemin))


def noter(p, fichiers):
    """Justesse par classe sur de vraies cartes, telles quelles."""
    import jax
    t = np.zeros((4, 4), int)
    for f in fichiers:
        petit, vu, v = charger(f)
        r = np.asarray(jax.jit(calcul)(p, entree(petit, vu)[None])).argmax(1)[0]
        for c in range(4):
            t[c] += np.bincount(r[v == CLASSES[c]], minlength=4)
    return t


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("sortie"); a.add_argument("--cartes", nargs="+"); a.add_argument("--essai", nargs="*", default=[])
    a.add_argument("--exemples", type=int, default=2400); a.add_argument("--tours", type=int, default=8); a.add_argument("--graine", type=int, default=0)
    a.add_argument("--processus", type=int, default=4)
    o = a.parse_args()
    import jax
    import jax.numpy as jnp
    t0 = time.time()
    with multiprocessing.get_context("spawn").Pool(o.processus) as equipe:
        X, Y = (np.concatenate(z) for z in zip(*equipe.map(lot, [(1000 * o.graine + k, 100, o.cartes) for k in range(o.exemples // 100)], chunksize=1)))
    print(f"{len(X)} exemples en {time.time() - t0:.0f} s, cases {np.bincount(Y[Y >= 0], minlength=4).tolist()}", flush=True)
    p = initial(jax.random.PRNGKey(o.graine))
    m, v = (jax.tree.map(jnp.zeros_like, p) for _ in range(2))
    poids = jnp.array([.6, 1., 1.2, 1.])

    def cout(p, x, y):
        s = jax.nn.log_softmax(calcul(p, x), axis=1)
        q = jnp.maximum(y, 0)
        w = poids[q] * (y >= 0)
        return -(jnp.take_along_axis(s, q[:, None], 1)[:, 0] * w).sum() / w.sum()

    @jax.jit
    def pas(p, m, v, x, y, t, taux):
        c, g = jax.value_and_grad(cout)(p, x, y)
        m = jax.tree.map(lambda a, b: .9 * a + .1 * b, m, g)
        v = jax.tree.map(lambda a, b: .999 * a + .001 * b * b, v, g)
        return jax.tree.map(lambda q, a, b: q - taux * (a / (1 - .9 ** t)) / (jnp.sqrt(b / (1 - .999 ** t)) + 1e-8), p, m, v), m, v, c
    M, t, melange = 12, 0, np.random.default_rng(o.graine)
    for tour in range(o.tours):
        for i in melange.permutation(len(X))[:len(X) // M * M].reshape(-1, M):
            t += 1
            taux = .002 * .5 * (1 + np.cos(np.pi * t / (o.tours * (len(X) // M))))
            p, m, v, c = pas(p, m, v, X[i].astype(np.float32), Y[i].astype(np.int32), t, taux)
        print(f"tour {tour + 1} : coût {float(c):.3f} ({time.time() - t0:.0f} s)", *([noter(p, o.essai).tolist()] if o.essai else []), flush=True)
    exporter(p, o.sortie)

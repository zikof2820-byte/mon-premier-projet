"""Entraîne le petit réseau qui dit si une étiquette de joueur est bien là, et de quel camp :
python3 lecteur_barre.py extraits sortie.npz analyse.json video [images à éviter.json]
python3 lecteur_barre.py entrainer sortie.onnx extraits.npz... [--tours 6]

Une étiquette, c'est le pseudo, le nombre et la barre de vie. Une partie est dessinée avec la police du jeu sur de vrais
décors, l'autre vient des unités que le suivi a tenues longtemps. Le réseau ne garde que des formes et des couleurs.
Entrée : 3 x 36 x 72 pixels. Sortie : rien, ennemi, allié, moi. Les extraits ne vont jamais sur GitHub.
"""
import argparse
import json
import multiprocessing
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent))
import detecter
from detecter import BARRE_H, BARRE_L, etiquette, largeur_barre

POLICE = str(ICI.parent / "police/LilitaOne-Regular.ttf")
CLASSES = ("rien", "ennemi", "allie", "moi")
FIN = 4
LETTRES = list("ABCDEFGHJKLMNPRSTUVWXYZabcdefghkmnprstuvwxyz_0123456789")
alea = np.random.default_rng(3)
_polices = {}


# --- Vrais extraits ---------------------------------------------------------------

def extraits(sortie, analyse, video, eviter=None):
    from extraire import images
    from interface import lire_vie_reseau
    cv2.setNumThreads(1)
    r = json.loads(Path(analyse).read_text(encoding="utf-8"))
    interdit = [int(n) for n in json.loads(Path(eviter).read_text(encoding="utf-8"))["images"]] if eviter else []
    seconde = r["cadence"]
    loin = lambda n: all(abs(n - m) > seconde / 2 for m in interdit)
    lieux = {}
    for u in r["unites"]:
        sur = len(u["vus"]) >= seconde / r["pas"] and u["type"] in CLASSES and sum(m["lue"] is not None for m in u["vus"]) > .5 * len(u["vus"])
        for m in u["vus"]:
            lieux.setdefault(m["image"], []).append((u["type"], *m["barre"], sur and m["lue"] is not None and m["mode"] != "estime"))
    ns = [e["image"] for e in r["etat"] if loin(e["image"])]
    ns = set(ns[::max(1, len(ns) // 600)])
    X, Y = [], []
    equipe = r.get("mode") == "3 contre 3"
    for n, _, i in images(video, voulues=ns):
        la = lieux.get(n, [])
        for t, cx, y, bon in la:
            if bon:
                l = largeur_barre(y, t == "moi")
                for _ in range(3):
                    v = etiquette(i, cx - l / 2 + alea.integers(-2, 3), y + alea.integers(-1, 2))
                    if v is not None:
                        X.append(v); Y.append(CLASSES.index(t))
        m = detecter.masques(i, equipe)
        faux = [(c[0], c[1]) for coul in ("rouge", "bleue", "mienne") for c in detecter.candidats(m, coul, coul == "mienne", r["zone"], seuil=1.3)]
        faux += [(int(alea.integers(r["zone"][0], r["zone"][1] - 60)), int(alea.integers(8, 560))) for _ in range(3)]
        for x, y in faux:
            if any(abs(x + 25 - q[1]) < 60 and abs(y - q[2]) < 30 for q in la) or lire_vie_reseau(i, x + 25, y)[1] > .5:
                continue            # une unité, ou peut-être une unité que le suivi a manquée
            v = etiquette(i, x, y)
            if v is not None:
                X.append(v); Y.append(0)
        for t, cx, y, bon in la:    # une étiquette mal cadrée n'en est pas une
            if bon:
                dx, dy = int(alea.choice([-1, 1]) * alea.integers(11, 34)), int(alea.integers(-16, 17))
                v = etiquette(i, cx - largeur_barre(y, t == "moi") / 2 + dx, y + dy)
                if v is not None:
                    X.append(v); Y.append(0)
    np.savez_compressed(sortie, x=np.stack(X), y=np.array(Y))
    print(sortie, dict(zip(CLASSES, np.bincount(Y, minlength=4).tolist())), flush=True)


# --- Étiquettes dessinées -----------------------------------------------------------

def ecrire(b, texte, corps, cx, cy, plein, contour, trait):
    from PIL import Image, ImageDraw, ImageFont
    cle = round(corps * FIN)
    if cle not in _polices:
        _polices[cle] = ImageFont.truetype(POLICE, cle)
    im = Image.new("RGBA", (BARRE_L * FIN, BARRE_H * FIN), tuple(int(c) for c in contour) + (0,))
    ImageDraw.Draw(im).text((cx * FIN, cy * FIN), texte, font=_polices[cle], fill=tuple(int(c) for c in plein) + (255,), anchor="mm",
                            stroke_width=round(trait * FIN), stroke_fill=tuple(int(c) for c in contour) + (255,))
    g = cv2.resize(np.array(im).astype(np.float32), (BARRE_L, BARRE_H), interpolation=cv2.INTER_AREA)
    a = g[..., 3:] / 255
    return b * (1 - a) + g[..., :3] * a


def teinte(t, s, v):
    return cv2.cvtColor(np.uint8([[[t % 180, np.clip(s, 0, 255), np.clip(v, 0, 255)]]]), cv2.COLOR_HSV2BGR)[0, 0].astype(np.float32)


def barre(b, x, y, l, h, part, plein, bouclier):
    """Rectangle arrondi cerné de sombre ; la partie vide est bleu nuit."""
    F = FIN
    im = np.zeros((BARRE_H * F, BARRE_L * F, 4), np.float32)
    def boite(x0, x1, y0, y1, c):
        r = (y1 - y0) / 2
        cv2.rectangle(im, (round((x0 + r) * F), round(y0 * F)), (round((x1 - r) * F), round(y1 * F)), (*map(float, c), 255.), -1)
        for q in (x0 + r, x1 - r):
            cv2.circle(im, (round(q * F), round((y0 + r) * F)), round(r * F), (*map(float, c), 255.), -1)
    bord = teinte(plein[0], alea.uniform(120, 230), alea.uniform(40, 120)) if alea.random() < .6 else teinte(118, 150, alea.uniform(20, 70))
    boite(x - 1.2, x + l + 1.2, y - 1.2, y + h + 1.2, bord)
    boite(x, x + l, y, y + h, teinte(118 + alea.uniform(-6, 6), alea.uniform(110, 200), alea.uniform(60, 130)))
    if part * l > h:
        boite(x, x + l * part, y, y + h, teinte(*plein))
        boite(x + 1, x + l * part - 1, y + .8, y + h * .5, teinte(plein[0], plein[1] * alea.uniform(.6, .95), plein[2] * 1.12))
    if bouclier:
        cv2.circle(im, (round(x * F), round((y + h / 2) * F)), round(4.6 * F), (150., 90., 90., 255.), -1)
        cv2.circle(im, (round(x * F), round((y + h / 2) * F)), round(3.4 * F), (250., 240., 235., 255.), -1)
    g = cv2.resize(im, (BARRE_L, BARRE_H), interpolation=cv2.INTER_AREA)
    a = g[..., 3:] / 255
    return b * (1 - a) + g[..., :3]


def abimer(b):
    """Teintes, voiles, flou et compression : tout ce qu'une vidéo partagée fait subir à l'image."""
    b = b.astype(np.float32)
    if alea.random() < .35:
        c = np.float32(alea.uniform(0, 255, 3)); f = alea.uniform(.05, .35)
        b = b * (1 - f) + c * f
    if alea.random() < .5:
        b = b * alea.uniform(.7, 1.2) + alea.uniform(-15, 35)
    if alea.random() < .6:
        f = alea.uniform(.4, .95)
        b = cv2.resize(cv2.resize(b, None, fx=f, fy=f, interpolation=cv2.INTER_AREA), (BARRE_L, BARRE_H), interpolation=cv2.INTER_CUBIC)
    elif alea.random() < .5:
        b = cv2.GaussianBlur(b, (0, 0), alea.uniform(.3, 1.))
    b = np.clip(b + alea.normal(0, alea.uniform(0, 5), b.shape), 0, 255).astype(np.uint8)
    if alea.random() < .7:
        b = cv2.imdecode(cv2.imencode(".jpg", b, [1, int(alea.integers(20, 90))])[1], 1)
    return b


def exemple(decors):
    """Une étiquette dessinée, ou un faux qui lui ressemble."""
    b = decors[alea.integers(len(decors))].astype(np.float32)
    if alea.random() < .5:                                # décor recoloré : d'autres cartes, d'autres sables
        h = cv2.cvtColor(b.astype(np.uint8), cv2.COLOR_BGR2HSV).astype(np.int16)
        h[..., 0] = (h[..., 0] + alea.integers(180)) % 180
        h[..., 1:] = np.clip(h[..., 1:] * alea.uniform(.6, 1.4, 2), 0, 255)
        b = cv2.cvtColor(h.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
    k = int(alea.choice(4, p=[.3, .4, .15, .15]))
    camp = k or int(alea.integers(1, 4))
    x, y = 10 + alea.uniform(-2.5, 2.5), 24 + alea.uniform(-1.5, 1.5)
    if not k and alea.random() < .5:                      # faux : tout est là, mais mal cadré
        x, y = x + alea.choice([-1, 1]) * alea.uniform(12, 45), y + alea.uniform(-14, 14)
        entier = True
    else:
        entier = bool(k)
    l, h = alea.uniform(48, 57) + 7 * (camp == 3), alea.uniform(5, 7)
    plein = {1: (alea.uniform(170, 182), alea.uniform(150, 240), alea.uniform(170, 255)), 2: (alea.uniform(88, 102), alea.uniform(130, 230), alea.uniform(200, 255)),
             3: (alea.uniform(38, 62), alea.uniform(130, 220), alea.uniform(180, 255))}[camp]
    morceaux = np.ones(3, bool) if entier else alea.random(3) < .45      # faux : un ou deux morceaux seulement
    if not entier and morceaux[1:].all():
        morceaux[alea.integers(1, 3)] = False
    nom = morceaux[0] and alea.random() < .92
    if nom:
        c = {1: teinte(alea.uniform(158, 178), alea.uniform(60, 130), alea.uniform(170, 250)), 2: teinte(alea.uniform(90, 100), alea.uniform(60, 150), 250),
             3: teinte(alea.uniform(50, 72), alea.uniform(150, 235), alea.uniform(190, 250))}[camp]
        fonce = teinte({1: 165, 2: 115, 3: 70}[camp], alea.uniform(90, 200), alea.uniform(20, 110))
        b = ecrire(b, "".join(alea.choice(LETTRES) for _ in range(alea.integers(3, 14))), alea.uniform(10, 13), x + l / 2 + alea.uniform(-4, 4),
                   y - 17 + alea.uniform(-1.5, 1.5), c, fonce, alea.uniform(.8, 1.6))
    if morceaux[1]:
        b = barre(b, x, y, l, h, min(1, alea.uniform(.05, 1.6)), plein, alea.random() < .2)
    if morceaux[2]:
        n = str(alea.integers(10, 100)) + "".join(str(alea.integers(10)) for _ in range(alea.choice([0, 1, 2, 3], p=[.05, .15, .65, .15])))
        blanc = alea.uniform(215, 255)
        b = ecrire(b, n, alea.uniform(11.3, 14), x + l / 2 + alea.uniform(-3, 3), y - 4.5 + alea.uniform(-1.5, 1.5), (blanc,) * 3,
                   teinte(alea.uniform(110, 175), alea.uniform(40, 200), alea.uniform(15, 100)), alea.uniform(.8, 1.8))
    if entier and alea.random() < .2:                     # touché : la barre blanchit
        voile = np.zeros((BARRE_H, BARRE_L, 1), np.float32)
        voile[int(y) - alea.integers(0, 8):int(y + h + 2)] = alea.uniform(.2, .8)
        b = b * (1 - voile) + 255 * voile
    if entier and alea.random() < .2:                     # haut de l'écran : le pseudo est coupé
        b[:alea.integers(3, 20)] = 0
    if entier and alea.random() < .2:                     # un objet passe devant un bord
        q = alea.integers(3, 14)
        s = np.s_[:, :q] if alea.random() < .3 else np.s_[:, -q:]
        b[s] = decors[alea.integers(len(decors))][s]
    return abimer(b), k


def lot(demande):
    global alea
    graine, n, decors = demande
    alea = np.random.default_rng(graine)
    x, y = zip(*(exemple(decors) for _ in range(n)))
    return np.stack(x), np.array(y)


# --- Réseau -------------------------------------------------------------------------

def entrainer(o):
    import jax
    import jax.numpy as jnp
    t0 = time.time()
    R = [np.load(f) for f in o.extraits]
    # chaque vidéo pèse autant qu'une autre, chaque camp autant qu'un autre
    Xr, Yr = np.concatenate([r["x"] for r in R]), np.concatenate([r["y"] for r in R])
    sorte = np.concatenate([k * 4 + r["y"] for k, r in enumerate(R)])
    combien = np.bincount(sorte)
    pr = (1 / np.sqrt(combien[sorte])) * np.where(Yr == 0, 1.5, np.where(Yr == 1, 1.5, .7))
    pr /= pr.sum()
    decors = Xr[(Yr == 0)][alea.integers(0, (Yr == 0).sum(), 4000)]
    with multiprocessing.get_context("spawn").Pool(4) as eq:
        X, Y = (np.concatenate(z) for z in zip(*eq.map(lot, [(k, 3000, decors) for k in range(o.dessins)], chunksize=1)))
    print(f"{len(X)} dessins, {len(Xr)} vrais extraits en {time.time() - t0:.0f} s", flush=True)
    Xt, Yt, X, Y = X[-2000:], Y[-2000:], X[:-2000], Y[:-2000]
    canaux, cle = (3, 12, 24, 32), jax.random.split(jax.random.PRNGKey(1), 8)
    p = {}
    for i, (a, b) in enumerate(zip(canaux, canaux[1:])):
        p[f"c{i}"], p[f"b{i}"] = jax.random.normal(cle[i], (b, a, 3, 3)) * np.sqrt(2 / (a * 9)), jnp.zeros(b)
    n = 32 * 5 * 9
    p["f0"], p["g0"] = jax.random.normal(cle[5], (n, 48)) * np.sqrt(2 / n), jnp.zeros(48)
    p["f1"], p["g1"] = jax.random.normal(cle[6], (48, 4)) * .05, jnp.zeros(4)

    def calcul(p, x):
        x = x.astype(jnp.float32).transpose(0, 3, 1, 2) / 255
        for i in range(3):
            x = jax.lax.conv_general_dilated(x, p[f"c{i}"], (2, 2), ((1, 1), (1, 1)), dimension_numbers=("NCHW", "OIHW", "NCHW"))
            x = jax.nn.relu(x + p[f"b{i}"][None, :, None, None])
        return jax.nn.relu(x.reshape(len(x), -1) @ p["f0"] + p["g0"]) @ p["f1"] + p["g1"]

    def cout(p, x, y):
        return -jnp.take_along_axis(jax.nn.log_softmax(calcul(p, x)), y[:, None], 1).mean() + 2e-5 * sum((v ** 2).sum() for v in p.values())

    @jax.jit
    def pas(p, m, v, x, y, t, taux):
        c, g = jax.value_and_grad(cout)(p, x, y)
        m = jax.tree.map(lambda a, b: .9 * a + .1 * b, m, g)
        v = jax.tree.map(lambda a, b: .999 * a + .001 * b * b, v, g)
        return jax.tree.map(lambda q, a, b: q - taux * (a / (1 - .9 ** t)) / (jnp.sqrt(b / (1 - .999 ** t)) + 1e-8), p, m, v), m, v, c
    m, v = (jax.tree.map(jnp.zeros_like, p) for _ in range(2))
    N, reel, t = 256, 128, 0
    par_tour = len(X) // (N - reel)
    for tour in range(o.tours):
        ordre, tires = alea.permutation(len(X)), alea.choice(len(Xr), (par_tour, reel), p=pr)
        for k in range(par_tour):
            t += 1
            i = ordre[k * (N - reel):(k + 1) * (N - reel)]
            r = Xr[tires[k]].astype(np.float32) * alea.uniform(.8, 1.15, (reel, 1, 1, 3)) + alea.uniform(-12, 25, (reel, 1, 1, 1))
            r = np.clip(r + alea.normal(0, 3, r.shape), 0, 255).astype(np.uint8)
            taux = .002 * .5 * (1 + np.cos(np.pi * t / (o.tours * par_tour)))
            p, m, v, c = pas(p, m, v, np.concatenate([X[i], r]), np.concatenate([Y[i], Yr[tires[k]]]), t, taux)
        print(f"tour {tour + 1} : coût {float(c):.4f}, dessins justes {100 * (np.asarray(calcul(p, Xt)).argmax(1) == Yt).mean():.1f} %  ({time.time() - t0:.0f} s)", flush=True)
    exporter(p, o.sortie)


def exporter(p, chemin):
    import onnx
    from onnx import TensorProto as T, helper as h, numpy_helper as nh
    n = []
    for i in range(3):
        n += [h.make_node("Conv", [f"r{i - 1}" if i else "x", f"c{i}", f"b{i}"], [f"v{i}"], kernel_shape=[3, 3], strides=[2, 2], pads=[1] * 4),
              h.make_node("Relu", [f"v{i}"], [f"r{i}"])]
    n += [h.make_node("Flatten", ["r2"], ["a"]), h.make_node("Gemm", ["a", "f0", "g0"], ["d"]), h.make_node("Relu", ["d"], ["e"]),
          h.make_node("Gemm", ["e", "f1", "g1"], ["o"]), h.make_node("Softmax", ["o"], ["y"], axis=1)]
    g = h.make_graph(n, "barre", [h.make_tensor_value_info("x", T.FLOAT, ["n", 3, BARRE_H, BARRE_L])], [h.make_tensor_value_info("y", T.FLOAT, ["n", 4])],
                     [nh.from_array(np.asarray(v, np.float32), k) for k, v in p.items()])
    m = h.make_model(g, opset_imports=[h.make_opsetid("", 13)], ir_version=8)
    onnx.checker.check_model(m)
    onnx.save(m, str(chemin))


if __name__ == "__main__":
    if sys.argv[1] == "extraits":
        extraits(*sys.argv[2:])
    else:
        a = argparse.ArgumentParser()
        a.add_argument("quoi"); a.add_argument("sortie"); a.add_argument("extraits", nargs="+")
        a.add_argument("--tours", type=int, default=6); a.add_argument("--dessins", type=int, default=16)
        entrainer(a.parse_args())

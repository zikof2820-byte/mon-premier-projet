"""Entraîne le petit réseau qui lit les points de vie :
python3 lecteur_vie.py sortie.onnx [--videos décors...] [--extraits fichiers.npz...] [--depart ancien.onnx] [--tours 8]

Les nombres sont dessinés avec la police du jeu ; les vidéos servent de décor derrière eux. S'y ajoutent
de vrais extraits, étiquetés par le lecteur général (extraits.py). Le réseau n'apprend que des chiffres.
Entrée : 18 x 54 pixels gris autour du nombre. Sortie : 5 places, chacune un chiffre ou vide.
"""
import argparse
import multiprocessing
import sys
import time
from pathlib import Path

import cv2
import jax
import jax.numpy as jnp
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent))
POLICE = str(ICI.parent / "police/LilitaOne-Regular.ttf")
H, L, FIN = 18, 54, 4            # FIN : on dessine 4 fois plus grand puis on réduit
alea = np.random.default_rng(7)
_polices = {}


def decors(videos):
    out = []
    from extraire import images
    for v in videos:
        for _, _, i in images(v, pas=45):
            g = i.min(axis=2)
            for _ in range(60):
                y, x = alea.integers(0, 560), alea.integers(360, 900)
                b = g[y:y + H, x:x + L]
                if b.shape == (H, L) and b.max() > 12:
                    out.append(b)
    return out


def fond(vrais):
    if vrais and alea.random() < .6:
        return vrais[alea.integers(len(vrais))].astype(np.float32)
    b = np.full((H, L), alea.uniform(0, 200), np.float32)
    for _ in range(alea.integers(0, 5)):
        x, y = alea.integers(-10, L), alea.integers(-6, H)
        b[max(0, y):max(0, y + alea.integers(2, 16)), max(0, x):max(0, x + alea.integers(3, 40))] = alea.uniform(0, 255)
    return cv2.GaussianBlur(b, (0, 0), alea.uniform(.3, 1.5))


def ecrire(b, texte, corps, cx, cy, blanc=255., contour=1.5):
    """Texte clair cerné de noir, posé avec une précision d'un quart de pixel."""
    cle = round(corps * FIN)
    if cle not in _polices:
        _polices[cle] = ImageFont.truetype(POLICE, cle)
    im = Image.new("LA", (L * FIN, H * FIN), (0, 0))
    ImageDraw.Draw(im).text((cx * FIN, cy * FIN), texte, font=_polices[cle], fill=(255, 255), anchor="mm",
                            stroke_width=round(contour * FIN), stroke_fill=(0, 255))
    g, a = (cv2.resize(np.array(im)[..., k].astype(np.float32), (L, H), interpolation=cv2.INTER_AREA) / 255 for k in (0, 1))
    return b * (1 - a) + g * blanc


def nombre():
    n = alea.choice([2, 3, 4, 5], p=[.05, .17, .6, .18])
    t = "".join(str(alea.integers(0, 10)) for _ in range(n))
    if alea.random() < .4:
        t = t[:-2] + "00" if n > 2 else t
    return (str(alea.integers(1, 10)) if t[0] == "0" else t[0]) + t[1:]


LETTRES = list("ABCDEFGHJKLMNPRSTUVWXYZabcdefghkmnprstuvwxyz_0123456789")


def mot():
    return "".join(alea.choice(LETTRES) for _ in range(alea.integers(4, 14)))


def exemple(vrais):
    b, cible = fond(vrais), np.full(5, 10)
    corps, dy = alea.uniform(11.3, 15), alea.uniform(-1.8, 3.2)
    y = int(round(13 + min(dy, 1.5) + alea.uniform(-1.5, .5)))
    if alea.random() < .85:     # la barre de vie, sous le nombre et souvent mordue par lui
        b[y - 1:] = alea.uniform(0, 70)
        plein, clair = int(alea.uniform(0, L)), alea.uniform(0, 255)
        b[y:, :plein] = clair
        b[y + 2:, :plein] = np.clip(clair * alea.uniform(.6, 1.2), 0, 255)
    if alea.random() < .45:     # le pseudo, juste au-dessus
        b = ecrire(b, mot(), alea.uniform(10, 13), 27 + alea.uniform(-8, 8), alea.uniform(-4, 1.2), alea.uniform(60, 255))
    sorte = alea.random()
    if sorte < .84:
        t = nombre()
        cible[:len(t)] = [int(c) for c in t]
        cx = alea.normal(27, 2.2) if alea.random() < .6 else alea.uniform(21, 35)
        demi = .29 * corps * len(t) + 1
        cx = np.clip(cx, min(27, demi), max(27, L - demi))
        b = ecrire(b, t, corps, cx, 8.3 + dy, alea.uniform(205, 262), alea.uniform(1, 2.2))
        if alea.random() < .2:  # touché : la barre et le bas des chiffres blanchissent
            voile = np.zeros((H, L), np.float32)
            voile[max(0, y - alea.integers(0, 7)):] = alea.uniform(.2, .75)
            b = b + (255 - b) * cv2.GaussianBlur(voile, (0, 0), .8)
    elif sorte < .92:           # gros nombre de dégâts coupé : ce n'est pas une vie
        b = ecrire(b, nombre(), alea.uniform(18, 30), alea.uniform(5, 50), alea.uniform(-2, 20))
    if alea.random() < .12:     # éclat ou objet qui mord sur un bord
        x = alea.integers(0, 12) if alea.random() < .5 else alea.integers(L - 12, L)
        cv2.circle(b, (int(x), int(alea.integers(0, H))), int(alea.integers(2, 6)), float(alea.uniform(100, 255)), -1)
    if alea.random() < .5:      # vidéo réduite puis agrandie
        f = alea.uniform(.6, .95)
        petit = cv2.resize(b.astype(np.float32), None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
        b = cv2.resize(petit, (L, H), interpolation=cv2.INTER_CUBIC)
    elif alea.random() < .6:
        b = cv2.GaussianBlur(b, (0, 0), alea.uniform(.25, .75))
    if alea.random() < .4:      # voile quand on est touché
        b = b * alea.uniform(.7, 1) + alea.uniform(0, 60)
    b = np.clip(b + alea.normal(0, alea.uniform(0, 7), b.shape), 0, 255).astype(np.uint8)
    if alea.random() < .7:
        b = cv2.imdecode(cv2.imencode(".jpg", b, [1, int(alea.integers(25, 90))])[1], 0)
    return b, cible


def lot(demande):
    global alea
    graine, n, vrais = demande
    alea = np.random.default_rng(graine)
    x, y = zip(*(exemple(vrais) for _ in range(n)))
    return np.stack(x), np.stack(y)


CANAUX = (1, 16, 24, 32)


def initial(cle):
    p, k = {}, jax.random.split(cle, 8)
    for i, (a, b) in enumerate(zip(CANAUX, CANAUX[1:])):
        p[f"c{i}"], p[f"b{i}"] = jax.random.normal(k[i], (b, a, 3, 3)) * np.sqrt(2 / (a * 9)), jnp.zeros(b)
    n = CANAUX[-1] * 3 * 12
    p["f0"], p["g0"] = jax.random.normal(k[5], (n, 96)) * np.sqrt(2 / n), jnp.zeros(96)
    p["f1"], p["g1"] = jax.random.normal(k[6], (96, 55)) * .05, jnp.zeros(55)
    return p


def calcul(p, x):
    """x : n x 1 x 18 x 54, entre 0 et 1."""
    for i, pas in enumerate(((1, 1), (2, 2), (2, 2))):
        x = jax.lax.conv_general_dilated(x, p[f"c{i}"], pas, "VALID" if i else "SAME", dimension_numbers=("NCHW", "OIHW", "NCHW"))
        x = jax.nn.relu(x + p[f"b{i}"][None, :, None, None])
    x = x.reshape(len(x), -1)
    x = jax.nn.relu(x @ p["f0"] + p["g0"])
    return (x @ p["f1"] + p["g1"]).reshape(-1, 5, 11)


def cout(p, x, y):
    s = jax.nn.log_softmax(calcul(p, x))
    return -jnp.take_along_axis(s, y[..., None], 2).mean()


def exporter(p, chemin):
    import onnx
    from onnx import TensorProto as T, helper as h, numpy_helper as nh
    n = [h.make_node("Conv", ["x" if i == 0 else f"r{i - 1}", f"c{i}", f"b{i}"], [f"v{i}"], kernel_shape=[3, 3],
                     strides=[1, 1] if i == 0 else [2, 2], pads=[1] * 4 if i == 0 else [0] * 4) for i in range(3)]
    n = [m for i in range(3) for m in (n[i], h.make_node("Relu", [f"v{i}"], [f"r{i}"]))]
    n += [h.make_node("Flatten", ["r2"], ["a"]), h.make_node("Gemm", ["a", "f0", "g0"], ["d"]), h.make_node("Relu", ["d"], ["e"]),
          h.make_node("Gemm", ["e", "f1", "g1"], ["o"]), h.make_node("Reshape", ["o", "forme"], ["q"]), h.make_node("Softmax", ["q"], ["y"], axis=2)]
    poids = [nh.from_array(np.asarray(v, np.float32), k) for k, v in p.items()] + [nh.from_array(np.array([-1, 5, 11]), "forme")]
    g = h.make_graph(n, "vie", [h.make_tensor_value_info("x", T.FLOAT, ["n", 1, H, L])], [h.make_tensor_value_info("y", T.FLOAT, ["n", 5, 11])], poids)
    m = h.make_model(g, opset_imports=[h.make_opsetid("", 13)], ir_version=8)
    onnx.checker.check_model(m)
    onnx.save(m, str(chemin))


def reprendre(chemin):
    import onnx
    from onnx import numpy_helper as nh
    return {t.name: jnp.asarray(nh.to_array(t)) for t in onnx.load(str(chemin)).graph.initializer if t.name != "forme"}


def varier(x):
    """Petites variations d'un vrai extrait : lumière, bruit, compression."""
    x = x.astype(np.float32) * alea.uniform(.8, 1.1, (len(x), 1, 1)) + alea.uniform(-10, 25, (len(x), 1, 1))
    return np.clip(x + alea.normal(0, 4, x.shape), 0, 255).astype(np.uint8)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("sortie"); a.add_argument("--videos", nargs="*", default=[]); a.add_argument("--extraits", nargs="*", default=[])
    a.add_argument("--depart"); a.add_argument("--tours", type=int, default=12); a.add_argument("--dessins", type=int, default=28)
    o = a.parse_args()
    t0 = time.time()
    vrais = decors(o.videos)
    with multiprocessing.get_context("spawn").Pool() as equipe:
        X, Y = (np.concatenate(z) for z in zip(*equipe.map(lot, [(k, 6000, vrais) for k in range(o.dessins)], chunksize=1)))
    reels = [np.load(f) for f in o.extraits]
    R = (np.concatenate([r["x"] for r in reels]), np.concatenate([r["y"] for r in reels])) if reels else None
    print(f"{len(vrais)} décors, {len(X)} dessins, {len(R[0]) if R else 0} vrais extraits en {time.time() - t0:.0f} s", flush=True)
    Xt, Yt, X, Y = X[-3000:], Y[-3000:], X[:-3000], Y[:-3000]
    if R:       # autant de poids pour chaque nombre : sinon « 9900 », affiché longtemps, domine tout
        _, sorte, combien = np.unique(R[1], axis=0, return_inverse=True, return_counts=True)
        poids = 1 / np.sqrt(combien[sorte.ravel()])
        poids /= poids.sum()
    p = reprendre(o.depart) if o.depart else initial(jax.random.PRNGKey(0))
    m, v = (jax.tree.map(jnp.zeros_like, p) for _ in range(2))

    @jax.jit
    def pas(p, m, v, x, y, t, taux):
        c, g = jax.value_and_grad(cout)(p, x, y)
        m = jax.tree.map(lambda a, b: .9 * a + .1 * b, m, g)
        v = jax.tree.map(lambda a, b: .999 * a + .001 * b * b, v, g)
        p = jax.tree.map(lambda q, a, b: q - taux * (a / (1 - .9 ** t)) / (jnp.sqrt(b / (1 - .999 ** t)) + 1e-8), p, m, v)
        return p, m, v, c
    N, t, reel = 256, 0, 96 if R else 0
    par_tour = len(X) // (N - reel)
    for tour in range(o.tours):
        ordre = alea.permutation(len(X))
        for k in range(par_tour):
            t += 1
            i = ordre[k * (N - reel):(k + 1) * (N - reel)]
            x, y = X[i], Y[i]
            if R:
                j = alea.choice(len(R[0]), reel, p=poids)
                x, y = np.concatenate([x, varier(R[0][j])]), np.concatenate([y, R[1][j]])
            taux = (.001 if o.depart else .002) * .5 * (1 + np.cos(np.pi * t / (o.tours * par_tour)))
            p, m, v, c = pas(p, m, v, x[:, None] / np.float32(255), y, t, taux)
        r = np.asarray(calcul(p, Xt[:, None] / 255.)).argmax(2)
        print(f"tour {tour + 1} : coût {float(c):.4f}, dessins exacts {100 * (r == Yt).all(1).mean():.1f} %  ({time.time() - t0:.0f} s)", flush=True)
    exporter(p, o.sortie)

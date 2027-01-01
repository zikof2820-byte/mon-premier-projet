"""Fabrique `cartes.json.gz` : le plan case par case de toutes les cartes du catalogue public de Brawlify.

    git clone --depth 1 --filter=blob:none --sparse https://github.com/Brawlify/CDN brawlify
    cd brawlify && git sparse-checkout set maps/regular
    python vision/apprentissage/cartes.py brawlify/maps/regular

Chaque image est découpée en cases ; les cases qui se ressemblent sont groupées, et chaque groupe prend le nom de
l'exemple le plus proche parmi ceux étiquetés à l'œil (`cartes_reference.npz`).
Les images restent chez Brawlify : seul le plan (des lettres) est gardé ici.
"""
import gzip
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

ICI = Path(__file__).parent
# taille de l'image -> (colonnes, lignes, marge en cases). Avec une marge, les objets sont dessinés une demi-case plus haut
FORMES = {(690, 1050): (21, 33, 1), (930, 930): (60, 60, 1), (1860, 1860): (60, 60, 1), (1174, 1174): (60, 60, 0),
          (932, 1463): (21, 33, 0), (870, 1230): (27, 39, 1), (570, 1050): (17, 33, 1)}
GEANTES = {1363, 1365, 1368, 1369, 1370}  # 100 x 100 cases, vérifié à l'œil
ECART = 17.                               # différence moyenne entre deux cases d'un même groupe


def numero(f):
    return int(f.stem) - 15000000


def cases(f, t=8):
    """Tableau lignes x colonnes x t x t x 3."""
    image = cv2.imread(str(f))
    h, l = image.shape[:2]
    c, r, m = (100, 100, 0) if numero(f) in GEANTES else FORMES[(l, h)]
    g = cv2.resize(image, ((c + 2 * m) * t, (r + 2 * m) * t), interpolation=cv2.INTER_AREA)
    g = cv2.copyMakeBorder(g, t, 0, 0, 0, cv2.BORDER_REPLICATE)
    y, x = t + m * t - (t // 2 if m else 0), m * t
    return g[y:y + r * t, x:x + c * t].reshape(r, t, c, t, 3).transpose(0, 2, 1, 3, 4)


def _lire(f):
    z = cases(f)
    return z.reshape(z.shape[0] * z.shape[1], -1), z.shape[:2]


def grouper(P):
    """Numéro de groupe de chaque case et centre des groupes, en un seul passage, des cases les plus communes aux plus rares."""
    cle = (P / 14).round().astype(np.int64) @ np.random.default_rng(0).integers(1, 2 ** 40, P.shape[1])
    _, premier, inverse, n = np.unique(cle, return_index=True, return_inverse=True, return_counts=True)
    U, ordre = P[premier], np.argsort(-n, kind="stable")
    C, carre, nc, limite = np.zeros((9000, P.shape[1]), np.float32), np.zeros(9000, np.float32), 0, ECART ** 2 * P.shape[1]
    groupe = np.zeros(len(U), int)
    for a in range(0, len(ordre), 4000):
        k = ordre[a:a + 4000]
        B, avant = U[k], nc
        b2 = (B * B).sum(1)
        d, j = np.full(len(k), 1e9), np.zeros(len(k), int)
        if nc:
            tout = b2[:, None] + carre[:nc] - 2 * B @ C[:nc].T
            j = tout.argmin(1)
            d = tout[np.arange(len(k)), j]
        groupe[k] = j
        for r in np.flatnonzero(d >= limite):
            if nc > avant:
                e = b2[r] + carre[avant:nc] - 2 * C[avant:nc] @ B[r]
                if e.min() < limite:
                    groupe[k[r]] = avant + e.argmin()
                    continue
            C[nc], carre[nc], groupe[k[r]] = B[r], b2[r], nc
            nc += 1
    return groupe[inverse.ravel()], C[:nc]


def nommer(C):
    """Chaque groupe prend le nom de l'exemple étiqueté à l'œil le plus proche."""
    R = np.load(ICI / "cartes_reference.npz")
    B = R["C"]
    return R["L"][((C * C).sum(1)[:, None] + (B * B).sum(1) - 2 * C @ B.T).argmin(1)]


def plans(dossier):
    fichiers = sorted(Path(dossier).glob("*.png"))
    with Pool() as p:
        lues = p.map(_lire, fichiers, chunksize=20)
    groupe, C = grouper(np.concatenate([a for a, _ in lues]).astype(np.float32))
    lettres, debut, par_plan = nommer(C)[groupe], 0, {}
    for f, (_, (h, l)) in zip(fichiers, lues):
        lignes = tuple("".join(x) for x in lettres[debut:debut + h * l].reshape(h, l))
        debut += h * l
        par_plan.setdefault(lignes, []).append(numero(f))
    return [dict(images=n, lignes=list(p)) for p, n in par_plan.items()]


if __name__ == "__main__":
    r = plans(sys.argv[1])
    sortie = Path(sys.argv[2]) if len(sys.argv) > 2 else ICI.parent / "cartes.json.gz"
    sortie.write_bytes(gzip.compress(json.dumps(dict(plans=r), separators=(",", ":")).encode(), 9, mtime=0))
    print(f"{len(r)} plans différents, tirés de {sum(len(p['images']) for p in r)} images -> {sortie}")

"""Vrais nombres découpés dans des vidéos, lus par le lecteur général : python3 extraits.py sortie.npz vidéo...

Un extrait n'est gardé que si deux cadrages différents donnent le même nombre avec certitude.
Les extraits restent sur l'ordinateur : ils ne vont jamais sur GitHub.
"""
import multiprocessing
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))


def lire_video(args):
    video, part, parts = args
    import detecter
    import interface
    from analyser import _preparer
    from extraire import images, zone_de_jeu
    _preparer(None)
    zone = zone_de_jeu([i for _, _, i in images(video, pas=300)])
    total = int(cv2.VideoCapture(video).get(cv2.CAP_PROP_FRAME_COUNT))
    pas = max(1, total // 700)
    out = []
    for n, _, i in images(video, voulues=set(list(range(0, total, pas))[part::parts])):
        for u in detecter.detecter(i, zone, lire=False):
            x, y = u.x, u.y - 2
            vue = interface.vignette(i, x, y)
            bouts = [interface.decoupe(i, x - d, y - 11, x + d, y + 2) for d in (22, 18)]
            if vue is None or any(b is None for b in bouts) or u.note < 2.4:
                continue
            (a, sa), (b, sb) = interface.lire(bouts)
            a, b = interface.nombre(a), interface.nombre(b)
            if a == b and a is not None and a >= 100 and min(sa, sb) > .6:
                # quelques cadrages voisins : le détecteur se trompe parfois d'un pixel ou deux
                for dx, dy in ((0, 0), (2, 0), (-2, 1), (0, -1)):
                    v = interface.vignette(i, x + dx, y + dy)
                    if v is not None:
                        out.append((v, a))
    return out


if __name__ == "__main__":
    q = 4
    with multiprocessing.get_context("spawn").Pool(q) as equipe:
        r = [x for l in equipe.map(lire_video, [(v, k, q) for v in sys.argv[2:] for k in range(q)], chunksize=1) for x in l]
    cibles = np.full((len(r), 5), 10)
    for k, (_, n) in enumerate(r):
        cibles[k, :len(str(n))] = [int(c) for c in str(n)][:5]
    np.savez_compressed(sys.argv[1], x=np.stack([v for v, _ in r]), y=cibles)
    print(f"{len(r)} extraits, {len({n for _, n in r})} nombres différents")

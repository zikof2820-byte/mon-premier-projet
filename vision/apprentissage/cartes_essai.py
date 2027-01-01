"""Essai de reconnaissance sur tous les plans, en simulation : `python3 cartes_essai.py 0 3` fait un plan sur trois à partir du premier.

Chaque plan est montré en partie (65 % d'une carte d'équipe, 35 x 40 cases d'une carte de Survivant), avec des cases mal lues
au taux mesuré sur les vraies vidéos et un décor tiré au hasard. Le plan est aussi retiré du catalogue, pour voir si une autre
carte serait inventée. Environ 2 secondes par plan. `python3 cartes_essai.py resume essai_*.jsonl` écrit `cartes_essai.json`.
"""
import json
import os
import sys
from pathlib import Path

os.environ["OMP_NUM_THREADS"] = os.environ["OPENBLAS_NUM_THREADS"] = "1"
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
import cartes


def essayer(q, p):
    g = np.random.default_rng(q)
    plan = cartes.simplifier(p["lignes"])
    h, l = len(plan), len(plan[0])
    if h != l and g.random() < .5:
        plan = cartes.tourner(plan)
    H, L = (round(.65 * h), l) if h != l else (min(h, 35), min(l, 40))
    y, x = g.integers(0, h - H + 1), g.integers(0, l - L + 1)
    vrai = np.array([[".#~b?".index(c) for c in r[x:x + L]] for r in plan[y:y + H]])
    vu, vrai = (vrai < 4) & (g.random((H, L)) > .03), np.minimum(vrai, 3)
    lu = (g.random((H, L, 1)) > cartes.LECTURE[vrai].cumsum(-1)).sum(-1).clip(0, 3)
    # un décor : 2 allures de sol, 3 de mur, 1 d'eau, 1 de buisson ; bruit réglé pour un peu moins de points par case que les vraies vidéos
    m = g.normal(size=(4, 3, 25))
    m[2:] = m[2:, :1]
    aspects = m[vrai, g.integers(0, 3, (H, L))] + g.normal(size=(H, L, 25))
    lignes = ["".join(".#~b"[c] if o else "?" for c, o in zip(r, s)) for r, s in zip(lu, vu)]
    r = cartes.reconnaitre(lignes, aspects=aspects)
    bonne = next(c for c in r if c["plan"] is p)
    famille = [c for c in r[:60] if cartes.meme_plan(bonne, c)]
    autres = [c for c in r if not any(c is d for d in famille)]
    apres = next(c for c in autres[1:] if not cartes.meme_plan(autres[0], c))
    return dict(images=p["images"], premier=any(r[0] is c for c in famille), points=bonne["points"], autre=autres[0]["points"], apres=apres["points"])


if __name__ == "__main__":
    if sys.argv[1] == "resume":
        R = [json.loads(l) for f in sys.argv[2:] for l in open(f)]
        sur = lambda a, b: a >= cartes.ASSEZ and a >= cartes.NETTEMENT * max(1., b)
        incertains = sorted(r["images"][0] for r in R if not (r["premier"] and sur(r["points"], r["autre"])))
        d = dict(plans=len(R), en_tete=sum(r["premier"] for r in R), inventes=sum(sur(r["autre"], r["apres"]) for r in R), incertains=incertains)
        (Path(__file__).parent.parent / "cartes_essai.json").write_text(json.dumps(d) + "\n", encoding="utf-8")
        print({k: v if k != "incertains" else len(v) for k, v in d.items()})
    else:
        depart, pas = map(int, sys.argv[1:3])
        with open(f"essai_{depart}.jsonl", "w") as s:
            for q, p in list(enumerate(cartes.bibliotheque()["plans"]))[depart::pas]:
                print(json.dumps(essayer(q, p)), file=s, flush=True)

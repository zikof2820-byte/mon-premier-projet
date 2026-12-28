"""Fiche de chaque carte connue : python3 catalogue.py        -> catalogue.csv (s'ouvre dans Excel)
                                  python3 catalogue.py 1390   -> la fiche et le plan d'une carte

Tout est calculé sur le plan. Une « ligne de tir » va jusqu'au premier mur ; l'eau et les buissons ne l'arrêtent pas.
"""
import csv
import json
import sys
from pathlib import Path

import cv2
import numpy as np

import cartes

ICI = Path(__file__).parent
FORMATS = {(21, 33): "équipes, 21 x 33", (60, 60): "Survivant, 60 x 60", (27, 39): "grande équipe, 27 x 39",
           (17, 33): "étroite, 17 x 33", (100, 100): "géante, 100 x 100"}
LOIN = {2: "surtout de près", 1: "mixte", 0: "favorable aux tireurs de loin"}


def ligne_de_tir(mur, distance=10):
    """Longueur moyenne d'un tir de `distance` cases au plus, dans 16 directions, depuis chaque case libre."""
    h, l = mur.shape
    y, x = np.nonzero(~mur)
    total = np.zeros(len(x))
    for a in np.arange(16) * np.pi / 8:
        libre = np.ones(len(x), bool)
        for d in np.arange(.5, distance + .01, .5):
            i, j = np.floor(x + .5 + d * np.cos(a)).astype(int), np.floor(y + .5 + d * np.sin(a)).astype(int)
            dedans = (i >= 0) & (j >= 0) & (i < l) & (j < h)
            libre &= dedans
            libre[dedans] &= ~mur[j[dedans], i[dedans]]
            total += libre * .5
    return float(total.mean() / 16)


def passages(bloque):
    """Endroits larges d'une seule case entre deux obstacles : les cases qui se touchent ne comptent qu'une fois."""
    b = np.pad(bloque, 1, constant_values=True)
    libre = ~b[1:-1, 1:-1]
    etroit = libre & ((b[1:-1, :-2] & b[1:-1, 2:]) | (b[:-2, 1:-1] & b[2:, 1:-1]))
    return int(cv2.connectedComponents(etroit.astype(np.uint8), connectivity=8)[0] - 1)


def grande_zone(vide):
    """Côté du plus grand carré de sol nu."""
    d = cv2.distanceTransform(np.pad(vide, 1).astype(np.uint8), cv2.DIST_C, 3)
    return int(2 * d.max() - 1) if d.max() else 0


def fiche(plan):
    a = np.array([list(l) for l in plan["lignes"]])
    part = lambda c: round(100 * float(np.isin(a, list(c)).mean()), 1)
    mur, eau = np.isin(a, list("#Xrs")), a == "~"
    return dict(images=" ".join(map(str, plan["images"])), format=FORMATS[a.shape[::-1]], murs=part("#Xrs"),
                blocs_indestructibles=int((a == "X").sum()), petits_obstacles=int(np.isin(a, list("rs")).sum()), caisses=int((a == "c").sum()),
                eau=part("~"), buissons=part("b"), passages_etroits=passages(mur | eau),
                zone_ouverte=grande_zone(np.isin(a, list(".c"))), ligne_de_tir=round(ligne_de_tir(mur), 2), cases_inconnues=int((a == "?").sum()))


def catalogue():
    fiches = [fiche(p) for p in cartes.bibliotheque()["plans"]]
    f = ICI / "cartes_noms.json"                      # nom, mode et statut, quand une source sûre les donne
    noms = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    for format_ in FORMATS.values():
        groupe = [x for x in fiches if x["format"] == format_]
        bas, haut = np.quantile([x["ligne_de_tir"] - x["buissons"] / 25 for x in groupe], [1 / 3, 2 / 3])   # les buissons cachent
        for x in groupe:
            v = x["ligne_de_tir"] - x["buissons"] / 25
            x["style"] = LOIN[2 if v < bas else 1 if v < haut else 0]
    for x in fiches:
        connus = [noms[n] for n in x["images"].split() if n in noms]
        for c in ("nom", "mode", "statut"):
            x[c] = " / ".join(dict.fromkeys(str(k[c]) for k in connus if k.get(c))) or "inconnu"
    return fiches


if __name__ == "__main__":
    fiches = catalogue()
    if len(sys.argv) > 1:
        for p, f in zip(cartes.bibliotheque()["plans"], fiches):
            if int(sys.argv[1]) in p["images"]:
                print("\n".join(f"{c.replace('_', ' ')} : {v}" for c, v in f.items()), "\n\n" + "\n".join(p["lignes"]))
    else:
        with open(ICI / "catalogue.csv", "w", newline="", encoding="utf-8-sig") as s:
            w = csv.DictWriter(s, fieldnames=list(fiches[0]), delimiter=";")
            w.writeheader()
            w.writerows({c: str(v).replace(".", ",") if isinstance(v, float) else v for c, v in f.items()} for f in fiches)
        print(f"{len(fiches)} plans -> {ICI / 'catalogue.csv'}")

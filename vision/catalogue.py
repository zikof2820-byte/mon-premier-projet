"""Fiche de chaque carte connue : python3 catalogue.py        -> catalogue.csv et CARTES.md (s'ouvre dans Excel)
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
VERIFIEES = {101, 102, 198, 199, 849, 487, 1390, 13, 188, 752, 34, 189, 751, 817, 944, 945, 946, 1194, 1239,
             947, 1195, 1250, 15, 789, 36, 937, 948, 949, 1307, 1308, 1309,    # cinq cartes et leurs variantes
             712, 739, 499, 709, 1273}    # Goalkeeper's Dream, Open Space, Jedna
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
    essai = json.loads((ICI / "cartes_essai.json").read_text(encoding="utf-8"))
    for format_ in FORMATS.values():
        groupe = [x for x in fiches if x["format"] == format_]
        bas, haut = np.quantile([x["ligne_de_tir"] - x["buissons"] / 25 for x in groupe], [1 / 3, 2 / 3])   # les buissons cachent
        for x in groupe:
            v = x["ligne_de_tir"] - x["buissons"] / 25
            x["style"] = LOIN[2 if v < bas else 1 if v < haut else 0]
    for x in fiches:
        numeros = [int(n) for n in x["images"].split()]
        connus = [cartes.noms()[n] for n in numeros if n in cartes.noms()]
        for c in ("nom", "mode", "statut"):
            x[c] = " / ".join(dict.fromkeys(str(k[c]) for k in connus if k.get(c))) or "inconnu"
        x["reconnaissance"] = ("vérifiée sur une vraie vidéo" if set(numeros) & VERIFIEES else
                               "incertaine en simulation" if numeros[0] in essai["incertains"] else "réussie en simulation")
    return fiches


def par_mode(fiches):
    """La page CARTES.md : les cartes rangées par mode."""
    modes = {}
    for x in fiches:
        for n in map(int, x["images"].split()):
            c = cartes.noms().get(n, dict(nom=f"n° {n}", mode="Mode et nom inconnus", statut="inconnu"))
            modes.setdefault(c["mode"], []).append((c["nom"], n, c["statut"], x))
    essai = json.loads((ICI / "cartes_essai.json").read_text(encoding="utf-8"))
    out = [f"""# Cartes connues, par mode de jeu

{len(fiches)} plans différents, tirés de {sum(len(m) for m in modes.values())} images de cartes : la même disposition revient souvent dans plusieurs modes ou décors.

- **Plans** : images publiques de [Brawlify/CDN](https://github.com/Brawlify/CDN), décodées case par case. Comparées à quatre cartes annotées à l'œil dans de vraies vidéos : 5440 cases justes sur 5466 (99,5 %). Dans les autres décors, de petits obstacles peuvent manquer.
- **Murs destructibles** : seuls les blocs dessinés avec un X sont notés indestructibles. C'est lu sur le dessin, pas vérifié en jeu.
- **Noms, modes, statut** : [API publique de Brawlify](https://api.brawlapi.com/v1/maps). Elle s'arrête à la carte 1356 et ne dit plus quelles cartes tournent aujourd'hui. « En service » veut dire « non désactivée », pas « dans la rotation du jour ».
- **Événement** : modes que l'on a classés ici comme temporaires. L'API ne donne pas la saison d'une carte.
- **Vérifiée** : reconnue dans une vraie vidéo. **Simulation** : reconnue à partir d'une vue partielle et brouillée du plan, ce qui ne remplace pas une vraie vidéo.
- **Incertaine** : la bonne carte sort bien en tête, mais sans assez d'écart ; le système répond alors « carte inconnue » au lieu de deviner.

Chaque carte (murs, eau, buissons, passages, zones ouvertes) est décrite dans `catalogue.csv`. `python3 catalogue.py 487` affiche une fiche et son plan.

Essai simulé : bonne carte en tête {essai['en_tete']} fois sur {essai['plans']}, avec assez d'écart {essai['plans'] - len(essai['incertains'])} fois. Quand la bonne carte est retirée du catalogue, une autre est annoncée à tort {essai['inventes']} fois sur {essai['plans']}.

| Mode | Cartes | En service | Événement | Anciennes | Vérifiées en vidéo | Réussies en simulation | Incertaines |
|---|---|---|---|---|---|---|---|"""]
    ordre = sorted(modes, key=lambda m: (m == "Mode et nom inconnus", -len(modes[m])))
    for m in ordre:
        s = lambda f: sum(map(f, modes[m]))
        out.append(f"| {m} | {len(modes[m])} | {s(lambda c: c[2] == 'en service')} | {s(lambda c: 'événement' in c[2])} | {s(lambda c: 'ancienne' in c[2])} | "
                   f"{s(lambda c: 'vraie' in c[3]['reconnaissance'])} | {s(lambda c: 'réussie' in c[3]['reconnaissance'])} | {s(lambda c: 'incertaine' in c[3]['reconnaissance'])} |")
    for titre, garder in (("Cartes encore incertaines", lambda c: "incertaine" in c[3]["reconnaissance"]), ("Toutes les cartes", lambda c: True)):
        out.append(f"\n## {titre}\n")
        for m in ordre:
            noms_ = {}
            for nom, n, statut, x in modes[m]:
                if garder((nom, n, statut, x)):
                    noms_.setdefault(nom, []).append((n, "ancienne" in statut))
            if noms_:
                out.append(f"- **{m}** : " + ", ".join(nom + ("" if nom.startswith("n° ") else f" ({', '.join(str(n) for n, _ in v)})") + (" †" if all(a for _, a in v) else "")
                                                       for nom, v in sorted(noms_.items())))
    out.append("\n† carte désactivée. Les nombres entre parenthèses sont les numéros du catalogue.\n")
    return "\n".join(out)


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
        (ICI / "CARTES.md").write_text(par_mode(fiches), encoding="utf-8")
        print(f"{len(fiches)} plans -> {ICI / 'catalogue.csv'} et CARTES.md")

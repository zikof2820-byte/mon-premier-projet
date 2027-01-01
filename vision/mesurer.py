"""Compare une analyse à la vérité terrain annotée à l'oeil : python3 mesurer.py sorties/partie-1/analyse.json

Une unité est « trouvée » si sa barre est à moins de 25 pixels de l'annotation et du bon côté.
"""
import json
import sys
from pathlib import Path

import numpy as np

from suivre import vers_sol

ICI = Path(__file__).parent


def comparer(analyse, verite, rayon=25):
    par_image = {}
    for u in analyse["unites"]:
        for m in u["vus"]:
            par_image.setdefault(m["image"], []).append((u, m))
    etat = {e["image"]: e for e in analyse["etat"]}
    r = dict(images=0, detail=[])
    for t in ("moi", "allie", "ennemi", "caisse"):
        r[t] = dict(attendus=0, trouves=0)
    vie, cubes, pieds, faux, restants, munitions, sup = [], [], [], [], [], [], []
    for n, v in ((int(k), v) for k, v in verite["images"].items()):
        proche = min(etat, key=lambda k: abs(k - n))
        if abs(proche - n) > 2:
            continue
        r["images"] += 1
        libres = list(par_image.get(proche, []))
        e = etat[proche]
        if v["restants"] is not None:
            restants.append(e["restants"] == v["restants"])
        if v["super"] is not None:
            sup.append(bool(e["super"]) == bool(v["super"]))
        for type_, x, y, px, py, hp, cu in v["unites"]:
            d = lambda c: np.hypot(c[1]["barre"][0] - x, c[1]["barre"][1] + 4 - y)
            c = min(libres, key=d, default=None)
            if type_ == "bord":     # coupé par l'écran : ne compte ni pour ni contre
                if c and d(c) < 45:
                    libres.remove(c)
                continue
            r[type_]["attendus"] += 1
            if c is None or d(c) > rayon or c[0]["type"] != type_:
                r["detail"].append(f"image {n} : {type_} manqué en ({x}, {y})")
                if hp is not None:
                    vie.append(False)
                continue
            libres.remove(c)
            r[type_]["trouves"] += 1
            m = c[1]
            if hp is not None:
                vie.append(m["vie"] == hp)
                if m["vie"] != hp:
                    r["detail"].append(f"image {n} : vie du {type_} lue {m['vie']}, attendue {hp}")
            if type_ != "caisse" and cu is not None:
                cubes.append((m["cubes"] or 0) == cu)
                if not cubes[-1]:
                    r["detail"].append(f"image {n} : cubes du {type_} lus {m['cubes']}, attendus {cu}")
            if py is not None:
                a, b = np.array(vers_sol(px, py)), np.array(vers_sol(*m["pieds"]))
                pieds.append(float(np.hypot(*(a - b))))
            if type_ == "moi" and v["munitions"] is not None:
                munitions.append(m["munitions"] == v["munitions"])
                if not munitions[-1]:
                    r["detail"].append(f"image {n} : munitions lues {m['munitions']}, attendues {v['munitions']}")
        for u, m in libres:
            faux.append((n, u["type"], m["barre"]))
            r["detail"].append(f"image {n} : {u['type']} en trop en {m['barre']}")
    compte = lambda l: dict(justes=int(sum(l)), sur=len(l))
    r.update(vie=compte(vie), cubes=compte(cubes), restants=compte(restants), munitions=compte(munitions), super=compte(sup),
             en_trop=len(faux), pieds_mediane=round(float(np.median(pieds)), 3) if pieds else None, pieds_90=round(float(np.quantile(pieds, .9)), 3) if pieds else None)
    return r


def comparer_tirs(tirs, attaques, verite):
    """Tirs en vol : même camp, même endroit (110 px) et au moins 4 images en commun. Attaques : à 20 images près."""
    dans = lambda n: any(a <= n <= b for a, b in verite["passages"])
    vols = [v for v in verite["attaques"] if v[3]]
    libres = [t for t in tirs if dans(t["debut"]) and t["camp"] in verite.get("camps", ("moi", "ennemi"))]
    trouves, rates = 0, []
    for camp, sorte, n, (a, b), ou in vols:
        bons = [t for t in libres if t["camp"] == camp and min(b, t["fin"]) - max(a, t["debut"]) >= 4
                and min(np.hypot(p[1] - ou[0], p[2] - ou[1]) for p in t["trajet"]) < 110]
        trouves += bool(bons)
        if not bons:
            rates.append(f"{camp} vers l'image {a}")
        for t in bons:
            libres.remove(t)
    miennes = [v for v in verite["attaques"] if v[0] == "moi"]
    reste = [x for x in attaques if dans(x["image"])]
    justes = 0
    for _, sorte, n, *_ in miennes:
        x = min((x for x in reste if x["sorte"] == sorte), key=lambda x: abs(x["image"] - n), default=None)
        if x and abs(x["image"] - n) <= 20:
            justes += 1
            reste.remove(x)
    return dict(vols=(trouves, len(vols)), faux=[(t["debut"], t["camp"]) for t in libres], rates=rates,
                attaques=(justes, len(miennes)), attaques_en_trop=[x["image"] for x in reste])


def comparer_coups(coups, verite, tolerance=20):
    """Coups reçus : (trouvés, attendus, images des coups en trop)."""
    proche = lambda n, l: any(abs(n - x) <= tolerance for x in l)
    images = [c["image"] for c in coups]
    return sum(proche(n, images) for n in verite), len(verite), [n for n in images if not proche(n, verite)]


def comparer_score(lus, verite, marge=0):
    """`lus` et `verite` : [nous, eux] par numéro d'image. Rend (justes, illisibles, faux, sur)."""
    paires = [(a, b) for n, v in verite.items() for a, b in zip(lus.get(int(n)) or (None, None), v) if b is not None]
    justes, vides = sum(a is not None and abs(a - b) <= marge for a, b in paires), sum(a is None for a, _ in paires)
    return justes, vides, len(paires) - justes - vides, len(paires)


def comparer_terrain(terrain, verite):
    """Tableau 4 x 4 : en ligne la vraie nature de la case (sol, mur, eau, buisson), en colonne celle lue."""
    m = np.zeros((4, 4), int)
    for v in verite["scenes"]:
        s = max(terrain, key=lambda s: min(s["fin"], v["fin"]) - max(s["debut"], v["debut"]), default=None)
        if s is None or min(s["fin"], v["fin"]) <= max(s["debut"], v["debut"]):
            continue
        dx, dy = v["origine"][0] - s["origine"][0], v["origine"][1] - s["origine"][1]
        for j, ligne in enumerate(v["lignes"]):
            for i, vrai in enumerate(ligne):
                if vrai != "?" and 0 <= j + dy < len(s["lignes"]) and 0 <= i + dx < len(s["lignes"][0]):
                    lu = s["lignes"][j + dy][i + dx]
                    if lu != "?":
                        m[".#~b".index(vrai), ".#~b".index(lu)] += 1
    return m


def afficher_terrain(m):
    for k, nom in enumerate(("sol", "mur", "eau", "buisson")):
        if m[k].sum():
            print(f"  {nom:8} {m[k, k]:4}/{m[k].sum():<4} {100 * m[k, k] / m[k].sum():5.1f} %   lu à tort ailleurs : {m[:, k].sum() - m[k, k]}")
    print(f"  total    {np.trace(m):4}/{m.sum():<4} {100 * np.trace(m) / max(1, m.sum()):5.1f} %")


def intervalle(k, n):
    """Intervalle de Wilson à 95 % : avec peu d'images, un score parfait ne prouve pas 100 %."""
    if not n:
        return 0, 0
    z, p = 1.96, k / n
    c, e = p + z * z / 2 / n, z * np.sqrt(p * (1 - p) / n + z * z / 4 / n / n)
    return (c - e) / (1 + z * z / n), (c + e) / (1 + z * z / n)


def afficher(r):
    print(f"{r['images']} images vérifiées")
    lignes = [(t, r[t]["trouves"], r[t]["attendus"]) for t in ("moi", "allie", "ennemi", "caisse") if t != "allie" or r[t]["attendus"]]
    lignes += [(c, r[c]["justes"], r[c]["sur"]) for c in ("vie", "cubes", "restants", "munitions", "super")]
    for nom, k, n in lignes:
        a, b = intervalle(k, n)
        print(f"  {nom:10} {k:3}/{n:<3} {100 * k / max(1, n):5.1f} %   (vraie valeur probable : {100 * a:.0f} à {100 * b:.0f} %)")
    print(f"  unités en trop : {r['en_trop']}   position : écart médian {r['pieds_mediane']} case, 90 % sous {r['pieds_90']}")
    for d in r["detail"]:
        print("   -", d)


def afficher_tirs(r):
    print(f"  tirs vus en vol : {r['vols'][0]}/{r['vols'][1]}, faux : {len(r['faux'])} {r['faux']}")
    print(f"  attaques du joueur : {r['attaques'][0]}/{r['attaques'][1]}, en trop : {len(r['attaques_en_trop'])}")
    for d in r["rates"]:
        print("   - manqué :", d)


def mesurer_scores(dossier):
    """Relit le score des images annotées. Les vidéos h, i et j ne sont pas dans le dépôt : `python mesurer.py --scores dossier`."""
    import score
    from extraire import apercus, images, zone_de_jeu
    for video, parts in json.loads((ICI / "verite/scores.json").read_text(encoding="utf-8"))["videos"].items():
        chemin = Path(dossier) / f"{video}.mp4"
        zone = zone_de_jeu(apercus(chemin))
        ns = {int(n) for v in parts.values() for n in v}
        vues = {n: i for n, _, i in images(chemin, voulues=ns)}
        forme = score.presentation([vues[n] for n in sorted(vues)], zone)
        lus = {n: score.lire_score(i, zone, forme) for n, i in vues.items()}
        for part, v in parts.items():
            juste, vide, faux, sur = comparer_score(lus, v, marge=forme is not None and forme["sorte"] == "pourcent")
            print(f"  {video} {part:10} : {juste}/{sur} justes, {vide} illisibles, {faux} faux")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--scores"]:
        mesurer_scores(sys.argv[2])
        raise SystemExit
    analyse = json.loads(Path(sys.argv[1] if len(sys.argv) > 1 else ICI / "sorties/partie-1/analyse.json").read_text(encoding="utf-8"))
    for nom in ("partie-1", "partie-1-bis"):
        print(f"\n== {nom}")
        afficher(comparer(analyse, json.loads((ICI / f"verite/{nom}.json").read_text(encoding="utf-8"))))
    if "tirs" in analyse:
        print("\n== tirs")
        afficher_tirs(comparer_tirs(analyse["tirs"], analyse["attaques"], json.loads((ICI / "verite/partie-1-tirs.json").read_text(encoding="utf-8"))))
    if "terrain" in analyse:
        print("\n== terrain")
        afficher_terrain(comparer_terrain(analyse["terrain"], json.loads((ICI / "verite/partie-1-terrain.json").read_text(encoding="utf-8"))))

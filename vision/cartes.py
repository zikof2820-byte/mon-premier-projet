"""Reconnaître la carte d'une partie en comparant le terrain lu dans la vidéo au plan des cartes connues.

Les plans viennent des images publiques de Brawlify (https://github.com/Brawlify/CDN), décodées par
`apprentissage/cartes.py`. Une case : « . » sol, « # » mur ou obstacle, « X » bloc indestructible, « r » barrière,
« s » pointes, « c » place de caisse, « ~ » eau, « b » buisson, « ? » inconnu.
"""
import gzip
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

ICI = Path(__file__).parent
LUES, VRAIES = ".#~b", ".#~b"
SIMPLE = str.maketrans("Xrsc", "###.")            # une caisse n'est pas toujours là : elle est repérée en direct
# chance de lire chaque lettre (colonnes) selon la vraie nature de la case (lignes), mesurée sur quatre vidéos du lot 3
LECTURE = np.array([[.970, .015, .005, .010], [.310, .600, .020, .070], [.110, .070, .770, .050], [.030, .015, .010, .945]])
FREQUENCE = np.array([.66, .12, .04, .18])       # part de chaque nature dans l'ensemble des cartes
GAIN = np.log(LECTURE / (FREQUENCE @ LECTURE))      # ce qu'apprend une case lue, en faveur d'une carte
PART_LECTURE = .25                               # la lecture case par case se trompe dans un décor nouveau : elle pèse peu
ALLURE = 1.                                      # la ressemblance entre cases de même nature, elle, ne dépend pas du décor
ASSEZ, NETTEMENT = 100., 2.                      # points au minimum, et combien de fois plus que toute autre carte
RECOUVRE = 120                                   # cases en commun au minimum


@lru_cache(maxsize=1)
def bibliotheque():
    with gzip.open(ICI / "cartes.json.gz", "rt", encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def noms():
    """{numéro: nom, mode, statut} d'après l'API publique de Brawlify ; les cartes les plus récentes n'y sont pas."""
    return {int(k): v for k, v in json.loads((ICI / "cartes_noms.json").read_text(encoding="utf-8")).items()}


def nom_de(images):
    """« Skull Creek (Survivant solo, Survivant duo) », ou « sans nom connu »."""
    connus = [noms()[n] for n in images if n in noms()]
    if not connus:
        return "sans nom connu"
    return f"{' / '.join(dict.fromkeys(c['nom'] for c in connus))} ({', '.join(dict.fromkeys(c['mode'] for c in connus))})"


def simplifier(lignes):
    return ["".join(l).translate(SIMPLE) for l in lignes]


def tourner(lignes):
    """L'équipe rouge voit la carte retournée : chacun a toujours son camp en bas."""
    return [l[::-1] for l in lignes[::-1]]


def _couches(lignes, lettres):
    a = np.array([list(l) for l in lignes])
    return np.stack([a == c for c in lettres]).astype(np.float32)


def reduire(aspects, vu, dimensions=6):
    """Aspect des cases vues (n x d) résumé en quelques nombres sans unité, rangés sur la grille."""
    a = aspects[vu].astype(np.float64)
    a -= a.mean(0)
    _, v = np.linalg.eigh(a.T @ a)
    a = a @ v[:, ::-1][:, :dimensions]
    out = np.zeros((dimensions, *vu.shape), np.float32)
    out[:, vu] = (a / np.maximum(a.std(), 1e-6)).T
    return out


@lru_cache(maxsize=None)
def _taille(n):
    """Première taille au-dessus de n qui se calcule vite."""
    def lisse(k):
        for p in (2, 3, 5):
            while k % p == 0:
                k //= p
        return k == 1
    while not lisse(n):
        n += 1
    return n


def comparer_plan(lu, plan, allures=None):
    """Meilleur calage du terrain lu sur un plan : (points, colonne, ligne, cases en commun, cases d'accord).

    `allures` : sur la bonne carte, bien calée, les cases de même nature se ressemblent, quel que soit le décor."""
    h, l = (_taille(a + b - 1) for a, b in zip(lu.shape[1:], plan.shape[1:]))
    F = np.fft.rfft2(plan, (h, l))
    L = np.fft.rfft2(lu[:, ::-1, ::-1], (h, l))
    points = np.fft.irfft2(PART_LECTURE * np.einsum("vhl,vk,khl->hl", F, GAIN.astype(np.float32), L), (h, l))
    commun = np.fft.irfft2(F.sum(0) * L.sum(0), (h, l))
    if allures is not None:
        A = np.fft.rfft2(allures[:, ::-1, ::-1], (h, l))
        n = np.maximum(np.fft.irfft2(F * L.sum(0), (h, l)), 0)                       # cases vues de chaque nature
        s = np.fft.irfft2(F[:, None] * A[None], (h, l))                                # somme des allures
        carre = np.fft.irfft2(F.sum(0) * np.fft.rfft2((allures ** 2).sum(0)[::-1, ::-1], (h, l)), (h, l))
        entre = np.where(n[:, None] > .5, s ** 2 / np.maximum(n[:, None], .5), 0).sum(axis=(0, 1))
        total = np.maximum(carre - (s.sum(0) ** 2).sum(0) / np.maximum(commun, 1), 1e-3)
        dedans = np.maximum(carre - entre, .02 * total)
        points = points + ALLURE * commun * np.log(total / dedans)
    points[commun < min(RECOUVRE, .5 * lu.sum())] = -1e9
    j, i = np.unravel_index(points.argmax(), points.shape)
    accord = np.fft.irfft2((F * L).sum(0), (h, l))[j, i]
    return float(points[j, i]), int(i - lu.shape[2] + 1), int(j - lu.shape[1] + 1), int(round(commun[j, i])), int(round(accord))


def reconnaitre(lignes, plans=None, aspects=None):
    """Cartes possibles pour un terrain lu, de la plus à la moins probable."""
    lu = _couches(lignes, LUES)
    allures = None if aspects is None else reduire(aspects, lu.any(0))
    lues = np.flatnonzero(lu.sum(0).any(0)), np.flatnonzero(lu.sum(0).any(1))
    if not len(lues[0]):
        return []
    x0, y0 = lues[0][0], lues[1][0]
    cadre = np.s_[:, y0:lues[1][-1] + 1, x0:lues[0][-1] + 1]
    lu, allures = lu[cadre], None if allures is None else allures[cadre]
    out = []
    for p in bibliotheque()["plans"] if plans is None else plans:
        simple = simplifier(p["lignes"])
        for tourne, lig in ((False, simple), (True, tourner(simple))):
            if tourne and (len(lig) == len(lig[0]) or lig == simple):
                continue
            pts, i, j, n, ok = comparer_plan(lu, _couches(lig, VRAIES), allures)
            out.append(dict(plan=p, points=round(pts, 1), tourne=tourne, colonne=i - int(x0), ligne=j - int(y0), communes=n, accord=ok))
    return sorted(out, key=lambda c: -c["points"])


def meme_plan(a, b, part=.85):
    """Deux cartes presque pareilles, superposées comme elles l'ont été sur la vidéo : des variantes d'un même plan."""
    if a["plan"] is b["plan"]:
        return True
    la, lb = ((tourner if c["tourne"] else list)(simplifier(c["plan"]["lignes"])) for c in (a, b))
    dx, dy = b["colonne"] - a["colonne"], b["ligne"] - a["ligne"]
    paires = [(v, lb[j + dy][i + dx]) for j, l in enumerate(la) if 0 <= j + dy < len(lb) for i, v in enumerate(l) if 0 <= i + dx < len(lb[0])]
    return len(paires) > .7 * len(la) * len(la[0]) and sum(x == y for x, y in paires) > part * len(paires)


def identifier(lectures, plans=None, assez=ASSEZ):
    """La carte d'une scène, ou None si rien n'est sûr.

    `lectures` : une ou plusieurs lectures (lignes, aspects) de la même scène, selon le calage de la grille."""
    meilleur = None
    for k, (lignes, aspects) in enumerate(lectures):
        r = reconnaitre(lignes, plans, aspects)
        if not r:
            continue
        a = r[0]
        proches = [c for c in r[1:40] if meme_plan(a, c)]
        autre = next((c["points"] for c in r[1:] if not any(c is p for p in proches)), 0.)
        c = dict(a, lecture=k, autre=round(max(autre, 1.), 1), variantes=sorted({n for p in proches for n in p["plan"]["images"]} - set(a["plan"]["images"])))
        if meilleur is None or c["points"] / c["autre"] > meilleur["points"] / meilleur["autre"]:
            meilleur = c
        if c["points"] >= 1.5 * assez and c["points"] >= 1.5 * NETTEMENT * c["autre"]:
            break                             # inutile d'essayer les autres calages
    if meilleur and meilleur["points"] >= assez and meilleur["points"] >= NETTEMENT * meilleur["autre"]:
        return meilleur
    return None


def departager(scenes, plans):
    """Entre des variantes presque pareilles, celle que l'ensemble des scènes de la vidéo appuie le plus.

    `scenes` : la lecture retenue de chaque scène reconnue. Rend (plan, avance en points sur la suivante)."""
    total = {id(p): 0. for p in plans}
    for lignes, aspects in scenes:
        for ident in total:
            p = next(p for p in plans if id(p) == ident)
            total[ident] += max((c["points"] for c in reconnaitre(lignes, [p], aspects)), default=0.)
    ordre = sorted(plans, key=lambda p: -total[id(p)])
    return ordre[0], round(total[id(ordre[0])] - total[id(ordre[1])], 1) if len(ordre) > 1 else None

"""Lit le score des modes à deux équipes : buts, gemmes, état des coffres.

Trois présentations sont connues, reconnues à leur forme et non au nom du mode :
- « points » : un nombre sur un bandeau uni, à côté d'un ballon (Brawl Ball) ;
- « gemmes » : un nombre dans un hexagone violet, et une barre d'une case par gemme ;
- « pourcent » : une barre qui se vide, avec son pourcentage écrit dessus (Braquage).
Un nombre dont on doute vaut None : il n'est jamais deviné.
"""
from collections import Counter

import cv2
import numpy as np

from pathlib import Path

from interface import chiffres_isoles

HAUT, COTE = 70, 300        # le coin de l'écran où se trouve le score de chaque équipe
CAMPS = ("nous", "eux")
TITRE = dict(points="Score", gemmes="Gemmes", pourcent="Coffres")


def _coin(image, zone, camp):
    return image[:HAUT, zone[0]:zone[0] + COTE] if camp == "nous" else image[:HAUT, zone[1] - COTE:zone[1]]


def _hsv(bout):
    return cv2.split(cv2.cvtColor(bout, cv2.COLOR_BGR2HSV))


def _suite(oui, trou=3):
    """La plus longue suite de vrais, en passant les trous d'au plus `trou` cases : (début, fin)."""
    x = np.flatnonzero(oui)
    if not len(x):
        return 0, 0
    bouts = np.split(x, np.flatnonzero(np.diff(x) > trou + 1) + 1)
    b = max(bouts, key=lambda b: b[-1] - b[0])
    return int(b[0]), int(b[-1]) + 1


# --- Gemmes ---------------------------------------------------------------------

def _hexagone(bout, camp):
    """Boîte (x, y, l, h) de l'hexagone violet, près du bord de l'écran."""
    t, s, v = _hsv(bout)
    n, _, st, _ = cv2.connectedComponentsWithStats(((t >= 126) & (t <= 150) & (s >= 90) & (v >= 170)).astype(np.uint8))
    for x, y, l, h, aire in sorted(st[1:].tolist(), key=lambda b: -b[4]):
        bord = x if camp == "nous" else bout.shape[1] - x - l
        vrai = round(1.125 * l)         # un grand nombre blanc cache le haut de l'hexagone : sa hauteur se déduit de sa largeur
        if 34 <= l <= 60 and .7 * l <= h <= 1.3 * l and aire >= .4 * l * h and bord <= 90 and y + h - vrai >= 0:
            return x, y + h - vrai, l, vrai
    return None


_nombres = {}


def _dessine(n):
    """Le nombre en entier, dans la police du jeu, ramené à 24 pixels de haut."""
    if n not in _nombres:
        from PIL import Image, ImageDraw, ImageFont
        police = ImageFont.truetype(str(Path(__file__).parent / "police/LilitaOne-Regular.ttf"), 60)
        toile = Image.new("L", (160, 90))
        ImageDraw.Draw(toile).text((20, 5), str(n), font=police, fill=255)
        g = np.array(toile)
        y, x = np.nonzero(g > 110)
        g = g[y.min():y.max() + 1, x.min():x.max() + 1]
        _nombres[n] = cv2.resize(g, (round(g.shape[1] * 24 / g.shape[0]), 24), interpolation=cv2.INTER_AREA).astype(np.float32)
    return _nombres[n]


def nombre_entier(gris, possibles):
    """Quand les chiffres se touchent : compare le nombre entier aux nombres dessinés. Rend (nombre, note, avance sur le suivant)."""
    n, _, st, _ = cv2.connectedComponentsWithStats((gris > 110).astype(np.uint8))
    b = [q for q in st[1:].tolist() if 12 <= q[3] <= 26 and q[2] >= 3]
    if not b:
        return None, 0.0, 0.0
    x0, x1, y0, y1 = min(q[0] for q in b), max(q[0] + q[2] for q in b), min(q[1] for q in b), max(q[1] + q[3] for q in b)
    vu, large = gris[y0:y1, x0:x1], (x1 - x0) * 24 / (y1 - y0)
    notes = []
    for k in possibles:
        d = _dessine(k)
        m = cv2.GaussianBlur(cv2.resize(vu, d.shape[::-1], interpolation=cv2.INTER_LINEAR), (0, 0), 1.2)
        notes.append((float(np.corrcoef(m.ravel(), cv2.GaussianBlur(d, (0, 0), 1.2).ravel())[0, 1]) - .6 * abs(large / d.shape[1] - 1), k))
    notes.sort(reverse=True)
    return notes[0][1], notes[0][0], notes[0][0] - notes[1][0] if len(notes) > 1 else 1.0


def _segments(bout, camp, boite, cases=10):
    """Combien de cases de la barre sont pleines. Elle part de l'hexagone. None si elle est cachée."""
    x, y, l, h = boite
    t, s, v = _hsv(bout)
    bande = np.s_[y + int(.55 * h):y + int(.75 * h)]
    t, s, v = t[bande], s[bande], v[bande]
    if camp == "nous":
        vide, plein = (t >= 108) & (t <= 118) & (s >= 200) & (v >= 110) & (v <= 185), (t >= 96) & (t <= 108) & (s >= 150) & (v >= 200)
        eclat = (t >= 80) & (t <= 100) & (s <= 150) & (v >= 235)
        cote = np.s_[:, x + l + 2:]
    else:
        vide, plein = ((t >= 168) | (t <= 4)) & (s >= 200) & (v >= 70) & (v <= 150), ((t >= 168) | (t <= 4)) & (s >= 150) & (v >= 200)
        eclat = ((t >= 160) | (t <= 10)) & (s >= 40) & (v >= 235)
        cote = np.s_[:, x - 2::-1]
    vide, plein, eclat = (m[cote].mean(axis=0) >= .6 for m in (vide, plein, eclat))
    debut, fin = _suite(vide | plein | eclat)
    if fin - debut < 150 or debut > 12:
        return None
    part = (plein | eclat)[debut:fin]
    k = np.flatnonzero(part)
    if not len(k):
        return 0
    if part[:k[-1] + 1].mean() < .7:
        return None
    return int(round(cases * (k[-1] + 1) / min(fin - debut, 205)))


def gemmes(bout, camp):
    boite = _hexagone(bout, camp)
    if boite is None:
        return None
    x, y, l, h = boite
    dedans = bout[y + int(.15 * h):y + int(.8 * h), x + 4:x + l - 4].min(axis=2).astype(np.float32)
    gris = np.clip((dedans - 150) * 2.5, 0, 255)
    pleines = _segments(bout, camp, boite)
    if pleines == 10:                # la barre s'arrête à 10 : au-delà, seul le nombre compte
        n, note, avance = nombre_entier(gris, range(10, 31))
        return n if note >= .6 and avance >= .04 else None
    n, note = chiffres_isoles(gris, 12, 26)
    if pleines is None:
        return n if n is not None and n < 10 and note >= .8 else None
    return pleines if n == pleines or n is None or note < .6 else None       # deux indices qui se contredisent : illisible


# --- Points ---------------------------------------------------------------------

def points(bout, camp):
    """Le nombre blanc posé sur le bandeau uni, entre le ballon et le bout du bandeau."""
    t, s, v = _hsv(bout)
    fond = ((t >= 106) & (t <= 118) if camp == "nous" else (t >= 168) | (t <= 4)) & (s >= 190) & (v >= 60)
    blanc = bout.min(axis=2)
    n, _, st, _ = cv2.connectedComponentsWithStats((blanc > 140).astype(np.uint8))
    trouves = []
    for x, y, l, h, aire in st[1:].tolist():
        if not (14 <= h <= 30 and 5 <= l <= 26 and x >= 6 and y >= 5):
            continue
        cadre = fond[y - 5:y + h + 5, x - 6:x + l + 6].copy()
        cadre[5:-5, 6:-6] = False
        if cadre.sum() >= .8 * (cadre.size - l * h):
            trouves.append((x, y, l, h))
    if len(trouves) != 1:
        return None
    x, y, l, h = trouves[0]
    k, note = chiffres_isoles(np.clip((blanc[y - 3:y + h + 3, x - 3:x + l + 3].astype(np.float32) - 110) * 2, 0, 255), 12, 32)
    return k if k is not None and note >= .7 else None


BOUT = 2.5          # pixels cachés par le contour, de chaque côté de la barre


# --- Pourcentages ----------------------------------------------------------------

def _couleurs_barre(bout, camp):
    t, s, v = _hsv(bout)
    if camp == "nous":
        plein = (t >= 94) & (t <= 106) & (s >= 85) & (s <= 175) & (v >= 200)
    else:
        plein = ((t >= 170) | (t <= 3)) & (s >= 210) & (v >= 200)
    return plein, (t >= 108) & (t <= 128) & (s >= 80) & (s <= 165) & (v >= 40) & (v <= 80)


def barre(bout, camp):
    """Place (x0, x1, y0, y1) de la barre des coffres, sous le texte. x0 : là où commence la couleur."""
    plein, vide = _couleurs_barre(bout, camp)
    lignes = []
    for y in range(3, 60):
        a, b = _suite(plein[y] | vide[y])
        bord = a if camp == "nous" else bout.shape[1] - b
        if 115 <= b - a <= 155 and bord <= 60 and plein[y, a:b].mean() > .02:
            lignes.append((y, a + int(np.flatnonzero(plein[y, a:b])[0]), b))
    if not 2 <= len(lignes) <= 30:
        return None
    y, a, b = np.array(lignes).T
    return int(np.median(a)), int(np.median(b)), int(y.min()), int(y.max()) + 1


def pourcent(bout, camp, place):
    """Part pleine de la barre, de 0 à 100. None pendant l'éclair blanc qui suit un coup."""
    x0, x1, y0, y1 = place
    plein, vide = (m[y0:y1, x0:x1].mean(axis=0) >= .5 for m in _couleurs_barre(bout, camp))
    if (plein | vide).mean() < .85:
        return None
    k = np.flatnonzero(plein)
    if not len(k):
        return 0
    return min(100, int(round(100 * (k[-1] + 1 + BOUT) / (x1 - x0)))) if plein[:k[-1] + 1].mean() > .8 else None


# --- Une vidéo entière -------------------------------------------------------------

def presentation(vues, zone):
    """Quelle sorte de score est affichée dans cette vidéo, et où. None si aucune n'est reconnue."""
    votes, places = Counter(), {c: [] for c in CAMPS}
    for v in vues:
        coins = {c: _coin(v, zone, c) for c in CAMPS}
        if all(_hexagone(coins[c], c) for c in CAMPS):
            votes["gemmes"] += 1
            continue
        lues = {c: barre(coins[c], c) for c in CAMPS}
        for c in CAMPS:
            places[c] += [lues[c]] if lues[c] else []
        if any(lues.values()):
            votes["pourcent"] += 1
        elif all(points(coins[c], c) is not None for c in CAMPS):
            votes["points"] += 1
    if not votes or votes.most_common(1)[0][1] < max(3, .4 * len(vues)):
        return None
    sorte = votes.most_common(1)[0][0]
    if sorte != "pourcent":
        return dict(sorte=sorte)
    if not all(places.values()):
        return None
    return dict(sorte=sorte, **{c: tuple(int(q) for q in np.median(places[c], axis=0)) for c in CAMPS})


def lire_score(image, zone, forme):
    """[nous, eux] : chacun un nombre, ou None s'il est caché ou douteux."""
    if forme is None:
        return None
    lire = dict(gemmes=gemmes, points=points).get(forme["sorte"])
    return [lire(_coin(image, zone, c), c) if lire else pourcent(_coin(image, zone, c), c, forme[c]) for c in CAMPS]


# --- Au fil de la partie --------------------------------------------------------------

def tenir(lectures, tenue, marge=0):
    """`lectures` : (seconde, nombre ou None). Rend les paliers (seconde, nombre) : une valeur ne compte
    que si elle est relue pendant `tenue` seconde, à `marge` près. Un éclat ou une erreur isolée disparaît."""
    out, essai, depuis = [], None, 0
    for t, v in lectures:
        if v is None:
            continue
        if essai is None or abs(v - essai) > marge:
            essai, depuis = v, t
        if t - depuis >= tenue and (not out or abs(essai - out[-1][1]) > marge):
            out.append((depuis, essai))
    return out


def paliers(analyse):
    """Pour chaque camp, les valeurs successives du score, une fois les éclats écartés."""
    sorte = analyse.get("score")
    if not sorte:
        return {}
    marge, tenue = (1, .3) if sorte == "pourcent" else (0, .4)
    return {c: tenir([(e["t"], e["score"][k]) for e in analyse["etat"] if e.get("score")], tenue, marge) for k, c in enumerate(CAMPS)}


def a_l_instant(paliers_du_camp, t):
    """La dernière valeur sûre à cette seconde, ou None."""
    return next((v for d, v in reversed(paliers_du_camp) if d <= t), None)


def evenements(analyse, pause=3.0):
    """Ce qui s'est passé au score : liste de dict(t, camp, quoi, de, a), dans l'ordre."""
    sorte, out = analyse.get("score"), []
    for camp, suite in paliers(analyse).items():
        for (_, avant), (t, v) in zip(suite, suite[1:]):
            if sorte == "points":
                out.append(dict(t=t, camp=camp, quoi="but" if v == avant + 1 else "remise" if v < avant else "saut", de=avant, a=v))
            elif sorte == "gemmes":
                quoi = "dix" if v >= 10 > avant else "perte" if v < avant else None
                out += [dict(t=t, camp=camp, quoi=quoi, de=avant, a=v)] if quoi else []
            elif v < avant:                                     # les coups qui s'enchaînent font un seul assaut
                d = out[-1] if out and out[-1]["camp"] == camp else None
                if d and t - d["fin"] <= pause:
                    d["fin"], d["a"] = t, v
                else:
                    out.append(dict(t=t, fin=t, camp=camp, quoi="assaut", de=avant, a=v))
            else:
                out.append(dict(t=t, fin=t, camp=camp, quoi="remise", de=avant, a=v))
    return sorted(out, key=lambda f: f["t"])


def raconter(analyse, minute):
    """Le score en français, pour le bilan."""
    sorte = analyse.get("score")
    p = paliers(analyse)
    if not sorte or not all(p.values()):
        return "Mode à deux équipes où l'on revient en jeu : le score n'a pas pu être lu"
    faits, fin = evenements(analyse), {c: p[c][-1][1] for c in CAMPS}
    unite = " %" if sorte == "pourcent" else ""
    titre = TITRE[sorte]
    lignes = [f"{titre}, dernière lecture : {fin['nous']}{unite} pour vous, {fin['eux']}{unite} pour eux" + (", à 1 % près" if sorte == "pourcent" else "")]
    pour = dict(nous="vous", eux="eux")
    for f in faits:
        if f["quoi"] == "but":
            dit = f"{'vous marquez' if f['camp'] == 'nous' else 'ils marquent'} ({f['a']})"
        elif f["quoi"] == "remise":
            dit = f"{'votre' if f['camp'] == 'nous' else 'leur'} compteur repasse de {f['de']} à {f['a']} : la vidéo enchaîne sans doute sur une autre partie"
        elif f["quoi"] == "saut":
            dit = f"le score pour {pour[f['camp']]} passe de {f['de']} à {f['a']} : un moment manque"
        elif f["quoi"] == "dix":
            dit = f"{'vous avez' if f['camp'] == 'nous' else 'ils ont'} au moins 10 gemmes ({f['a']})"
        elif f["quoi"] == "perte":
            dit = f"{'vous passez' if f['camp'] == 'nous' else 'ils passent'} de {f['de']} à {f['a']} gemmes"
        else:
            dit = f"{'votre coffre' if f['camp'] == 'nous' else 'leur coffre'} passe de {f['de']} à {f['a']} %" + (" : détruit" if f["a"] == 0 else "")
        lignes.append(f"  - {minute(f['t'])} : {dit}")
    return "\n".join(lignes)

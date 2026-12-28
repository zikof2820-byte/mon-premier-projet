"""Lit ce que le jeu écrit à l'écran : noms, points de vie, compteur, munitions, Super, cubes."""
import difflib
import json
import re
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

_lecteur = None


def _ocr():
    global _lecteur
    if _lecteur is None:
        from rapidocr_onnxruntime import RapidOCR
        _lecteur = RapidOCR()
    return _lecteur


def lire(images):
    """Lit des petites images d'une seule ligne. Rend [(texte, certitude)]."""
    return [(t, float(c)) for t, c in _ocr().text_recognizer(images)[0]] if images else []


CONFUS = str.maketrans({"O": "0", "o": "0", "D": "0", "Q": "0", "I": "1", "l": "1",
                        "S": "5", "s": "5", "B": "8", "Z": "2", "z": "2"})


def nombre(texte):
    chiffres = re.sub(r"\D", "", texte.translate(CONFUS))
    return int(chiffres) if 1 <= len(chiffres) <= 5 else None


def decoupe(image, x0, y0, x1, y1, fois=4):
    x0, y0, x1, y1 = (int(round(v)) for v in (max(0, x0), max(0, y0), x1, y1))
    bout = image[y0:y1, x0:x1]
    if bout.shape[0] < 6 or bout.shape[1] < 6:
        return None
    return cv2.resize(bout, None, fx=fois, fy=fois, interpolation=cv2.INTER_CUBIC)


# --- Au-dessus de chaque unité -------------------------------------------------

_vie = None


def _lecteur_vie():
    """Petit réseau entraîné sur des nombres dessinés : voir apprentissage/lecteur_vie.py."""
    global _vie
    if _vie is None:
        import onnxruntime as ort
        reglages = ort.SessionOptions()
        reglages.intra_op_num_threads = 1       # trop petit pour gagner à être partagé
        _vie = ort.InferenceSession(str(Path(__file__).parent / "lecteur_vie.onnx"), reglages, providers=["CPUExecutionProvider"])
    return _vie


def lire_vie_reseau(image, cx, y):
    """Rend (nombre, certitude) : la certitude est celle du chiffre le moins sûr."""
    vue = vignette(image, cx, y)
    if vue is None:
        return None, 0.0
    p = _lecteur_vie().run(None, {"x": vue[None, None].astype(np.float32) / 255})[0][0]
    places, sur = p.argmax(axis=1), float(p.max(axis=1).min())
    n = int((places < 10).sum())
    if n < 2 or (places[:n] == 10).any() or places[0] == 0:
        # rien d'écrit ici, ou bien un nombre à moitié caché
        return None, 0.0 if n < 2 else .1
    return int("".join(map(str, places[:n]))), sur


def lire_vie_generale(image, cx, y):
    """Avec le lecteur de texte général : environ cent fois plus lent."""
    votes, lus = {}, 0
    for demi in (22, 18):
        bout = decoupe(image, cx - demi, y - 11, cx + demi + (demi == 18), y + 2)
        if bout is None:
            continue
        texte, sur = lire([bout])[0]
        lus += 1
        n = nombre(texte)
        if n is not None and n >= 10:
            votes[n] = votes.get(n, 0) + sur
    if not votes:
        return None, 0.0
    n = max(votes, key=votes.get)
    return n, votes[n] / lus


def lire_vie(image, cx, y):
    """Le nombre au-dessus de la barre dont le haut est à `y`. Rend (nombre, certitude).
    Le petit réseau d'abord ; le lecteur général seulement s'il hésite entre deux chiffres."""
    n, sur = lire_vie_reseau(image, cx, y)
    if sur >= .9 or sur == 0:
        return n, sur
    autre, autre_sur = lire_vie_generale(image, cx, y)
    return (autre, autre_sur) if autre is not None and autre_sur >= .5 else (n, sur / 2)


_dessins = {}


def _dessin(nombre, corps):
    """Le nombre en blanc cerné de noir, comme dans le jeu."""
    if (nombre, corps) not in _dessins:
        from PIL import Image, ImageDraw, ImageFont
        police = ImageFont.truetype(str(Path(__file__).parent / "police/LilitaOne-Regular.ttf"), round(corps * 8))
        trait = round(corps * 8 * .13)
        x0, y0, x1, y1 = police.getbbox(str(nombre), stroke_width=trait)
        toile = Image.new("L", (x1 - x0, y1 - y0), 0)
        ImageDraw.Draw(toile).text((-x0, -y0), str(nombre), font=police, fill=255, stroke_width=trait, stroke_fill=0)
        g = np.array(toile)
        _dessins[(nombre, corps)] = cv2.resize(g, (max(1, round(g.shape[1] / 8)), max(1, round(g.shape[0] / 8))), interpolation=cv2.INTER_AREA)
    return _dessins[(nombre, corps)]


CORPS = (12.0, 12.5, 13.0, 13.5)


def vignette(image, cx, y):
    """Petit morceau d'image autour du nombre, gardé pour départager les lectures."""
    x0, y0 = int(round(cx)) - 27, int(round(y)) - 13
    if x0 < 0 or y0 < 0:
        return None
    b = image[y0:y0 + 18, x0:x0 + 54]
    return b.min(axis=2) if b.shape[:2] == (18, 54) else None


def ressemblance(vue, nombre):
    """À quel point l'image ressemble à ce nombre dessiné, de -1 à 1."""
    notes = [-1.0]
    for corps in CORPS:
        d = _dessin(nombre, corps)
        if d.shape[0] <= vue.shape[0] and d.shape[1] <= vue.shape[1]:
            notes.append(float(cv2.matchTemplate(vue, d, cv2.TM_CCOEFF_NORMED).max()))
    return max(notes) - .06 * max(0, 4 - len(str(nombre)))   # « 700 » se retrouve dans « 4700 »


def lire_nom(image, cx, y):
    bout = decoupe(image, cx - 48, y - 24, cx + 48, y - 9)
    return lire([bout])[0][0].strip() if bout is not None else ""


def _gabarits():
    """Les chiffres 0 à 9 dessinés avec Lilita One (police libre, proche de celle du jeu)."""
    global _modeles
    if _modeles is None:
        from PIL import Image, ImageDraw, ImageFont
        police = ImageFont.truetype(str(Path(__file__).parent / "police/LilitaOne-Regular.ttf"), 60)
        _modeles = []
        for c in "0123456789":
            toile = Image.new("L", (90, 90))
            ImageDraw.Draw(toile).text((20, 5), c, font=police, fill=255)
            gris = np.array(toile)
            ys, xs = np.nonzero(gris > 110)
            _modeles.append((_cadrer(gris), (np.ptp(xs) + 1) / (np.ptp(ys) + 1)))
    return _modeles


_modeles = None


def _cadrer(gris):
    ys, xs = np.nonzero(gris > 110)
    bout = gris[ys.min():ys.max() + 1, xs.min():xs.max() + 1].astype(np.float32)
    h, l = bout.shape
    petit = cv2.resize(bout, (max(1, round(l * 24 / h)), 24), interpolation=cv2.INTER_AREA if h > 24 else cv2.INTER_CUBIC)[:, :24]
    toile = np.zeros((24, 24), np.float32)
    x = (24 - petit.shape[1]) // 2
    toile[:, x:x + petit.shape[1]] = petit
    return cv2.GaussianBlur(toile, (0, 0), 1.2)


def chiffres_isoles(gris, haut_min, haut_max):
    """`gris` : le texte en clair sur fond noir. Rend (nombre, ressemblance)."""
    n, _, s, _ = cv2.connectedComponentsWithStats((gris > 110).astype(np.uint8))
    bouts = sorted((s[k] for k in range(1, n)
                    if haut_min <= s[k][3] <= haut_max and 3 <= s[k][2] <= haut_max and s[k][4] >= 1.5 * haut_min), key=lambda b: b[0])
    if not 1 <= len(bouts) <= 2:
        return None, 0.0
    valeur, notes = 0, []
    for x, y, l, h, _ in bouts:
        img = _cadrer(gris[y:y + h, x:x + l])
        # la largeur compte : c'est ce qui distingue le mieux un 1 d'un 3 ou d'un 7
        r = [float(np.corrcoef(img.ravel(), m.ravel())[0, 1]) - .6 * abs(l / h - f) for m, f in _gabarits()]
        valeur = valeur * 10 + int(np.argmax(r))
        notes.append(max(r))
    return valeur, min(notes)


def lire_cubes(image, cx, y, moi=False):
    """Le petit nombre vert à droite de l'éclair. None s'il n'y en a pas de lisible."""
    haut, bas = (int(y - 47), int(y - 29)) if moi else (int(y - 43), int(y - 25))
    x0 = int(cx - 3)
    if haut < 0 or x0 < 0:
        return None
    bout = image[haut:bas, x0:x0 + 26].astype(np.float32)
    if bout.size == 0:
        return None
    b, v, r = cv2.split(bout)
    n, note = chiffres_isoles(np.clip((v - 95) * 1.7, 0, 255) * (v - np.maximum(r, b) > 45), 9, 16)
    return n if note >= .7 else None


# --- Le joueur -----------------------------------------------------------------

def munitions(image, cx, y, segments=3):
    """Segments orange pleins sous la barre de vie. None quand le jeu fait clignoter la barre."""
    l = 56.5 + .0145 * y
    bande = image[int(round(y)) + 9:int(round(y)) + 15, int(cx - l / 2) - 2:int(cx + l / 2) + 2]
    if bande.size == 0:
        return None
    t, s, v = cv2.split(cv2.cvtColor(bande, cv2.COLOR_BGR2HSV))
    rouge = (((t >= 165) | (t <= 3)) & (s > 90)).mean(axis=1)
    orange = ((t >= 4) & (t <= 20) & (s >= 140) & (v >= 170))
    ligne = int(orange.mean(axis=1).argmax())     # la rangée la plus nette, à un pixel près
    if orange[ligne].mean() < .2 and np.sort(rouge)[-3:].mean() > .5:
        return None
    return int(min(segments, orange[ligne].sum() // (.72 * l / segments)))


def super_pret(image, centre=(905, 430), rayon=30):
    """Bouton du Super : orange = prêt, bleu = en charge. None s'il n'est pas à sa place, car il
    suit le pouce pendant la visée. Sa place dépend du téléphone et des réglages du joueur."""
    x, y = centre
    t, s, v = cv2.split(cv2.cvtColor(image[y - rayon:y + rayon, x - rayon:x + rayon], cv2.COLOR_BGR2HSV))
    if ((t >= 10) & (t <= 32) & (s >= 90) & (v >= 200)).mean() > .3:
        return True
    return False if ((t >= 98) & (t <= 120) & (s >= 50)).mean() > .45 else None


# --- Compteur du mode Survivant --------------------------------------------------

def restants(image, x0=115):
    """« Brawlers restants : N ». Le nombre change de place avec la largeur du texte : on prend
    ce qui suit les deux-points, après avoir vérifié que la phrase est bien là."""
    bout = image[4:46, max(0, x0 + 8):x0 + 345]
    grand = cv2.resize(bout[:32], None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    texte = lire([grand])[0][0]
    if max(ressemble(texte, "Brawlers restants"), ressemble(texte, "Brawlers left")) < .6:
        return None
    gris = bout.min(axis=2)
    n, _, s, _ = cv2.connectedComponentsWithStats((gris > 150).astype(np.uint8))
    lettres = sorted((s[k] for k in range(1, n) if s[k][4] >= 25), key=lambda b: b[0])
    for k in range(1, len(lettres)):        # le décor clair, loin après la fin du texte
        if k >= 8 and lettres[k][0] - lettres[k - 1][0] - lettres[k - 1][2] > 16:
            lettres = lettres[:k]
            break
    if len(lettres) < 8:
        return None
    # les chiffres sont plus hauts que les minuscules et que les deux-points qui les précèdent
    debut, majuscule = len(lettres), max(b[3] for b in lettres[:12] if b[3] < 26)
    while debut and lettres[debut - 1][3] >= .85 * majuscule:
        debut -= 1
    if debut == len(lettres):
        return None
    x, fin = lettres[debut][0] - 2, lettres[-1][0] + lettres[-1][2] + 3
    gris = gris[:, x:fin]
    n, note = chiffres_isoles(np.where(gris > 90, gris, 0).astype(np.float32), 13, 24)
    if n is None or note < .5:
        return None
    return 10 if n >= 10 and n // 10 == 1 else n if 1 <= n <= 9 else None   # jamais plus de 10 joueurs


# --- Trois contre trois : portraits, manches, mode spectateur -----------------------

NOTRES, LEURS, MANCHES = (95, 151, 208), (1078, 1134, 1191), (609, 640, 671)


def _part(hsv, bas, haut):
    return float((cv2.inRange(hsv, bas, haut) > 0).mean())


def _rouge_vif(hsv):
    return _part(hsv, (0, 190, 190), (5, 255, 255)) + _part(hsv, (172, 190, 190), (180, 255, 255))


def equipes(image):
    """Bandeaux du haut en 3 contre 3 : qui est encore debout, manches gagnées. None dans les autres modes."""
    hsv = cv2.cvtColor(image[:60], cv2.COLOR_BGR2HSV)
    marine = _part(hsv[24:38, 234:244], (105, 190, 40), (120, 255, 150))
    bordeaux = _part(hsv[24:38, 1216:1236], (165, 170, 35), (180, 255, 130)) + _part(hsv[24:38, 1216:1236], (0, 170, 35), (6, 255, 130))
    if marine < .6 or bordeaux < .6:
        return None

    def debout(x):
        trait = np.array([hsv[32 + d - 2:32 + d + 3, x - d - 1:x - d + 2] for d in range(-18, 19, 3)])
        return _rouge_vif(trait.reshape(1, -1, 3)) < .6

    def gagnant(x):
        anneau = np.concatenate([hsv[24:41, x - 9:x - 6].reshape(-1, 3), hsv[24:41, x + 7:x + 10].reshape(-1, 3)])[None]
        return "eux" if _rouge_vif(anneau) > .3 else "nous" if _part(anneau, (92, 150, 170), (108, 255, 255)) > .3 else None
    return dict(nous=[debout(x) for x in NOTRES], eux=[debout(x) for x in LEURS], manches=[gagnant(x) for x in MANCHES])


def _couleurs_du_haut(image):
    h, s, _ = cv2.split(cv2.cvtColor(image[:60], cv2.COLOR_BGR2HSV))
    return (h >= 92) & (h <= 122) & (s >= 110), ((h >= 165) | (h <= 6)) & (s >= 150)


def bandeau_fixe(vues, zone):
    """Dans tous les modes à deux équipes, le score est bleu en haut à gauche et rouge en haut à droite, sans bouger.

    Rend les pixels (bleus, rouges) qui restent en place d'une vue à l'autre, ou None (Survivant)."""
    if not len(vues):
        return None
    bleu, rouge = (np.mean(c, axis=0) >= .75 for c in zip(*map(_couleurs_du_haut, vues)))
    bleu[:, zone[0] + 300:], rouge[:, :zone[1] - 300] = False, False
    return (bleu, rouge) if min(bleu.sum(), rouge.sum()) >= 400 else None


def bandeau_visible(image, bandeau):
    """Combien des deux côtés du bandeau sont affichés : 0, 1 ou 2. En Braquage, la barre d'un coffre presque cassé disparaît."""
    return sum(bool(c[ou].mean() > .5) for c, ou in zip(_couleurs_du_haut(image), bandeau))


def spectateur(image):
    """Le bouton « Regarder : » n'apparaît qu'une fois éliminé : la caméra suit alors quelqu'un d'autre."""
    return _part(cv2.cvtColor(image[528:572, 1024:1232], cv2.COLOR_BGR2HSV), (104, 170, 215), (114, 255, 255)) > .5


# --- Écran de chargement : quel joueur joue quel Brawler ---------------------------

FRANCAIS = {"BARTABA": "Barley", "EL COSTO": "El Primo"}   # vus dans la première vidéo


def noms_brawlers():
    d = json.loads((Path(__file__).parent.parent / "data/brawlstars/brawlers.json").read_text(encoding="utf-8"))
    liste = d["brawlers"] if isinstance(d, dict) else d
    return {b["name"].upper(): b["name"] for b in liste} | FRANCAIS


def ressemble(a, b):
    n = lambda s: re.sub(r"[\W_]", "", s).lower()
    return difflib.SequenceMatcher(None, n(a), n(b)).ratio()


def joueurs(vues, zone=(115, 1167)):
    """`vues` : images de l'écran de chargement. Rend [(textes lus du pseudo, Brawler, est-ce moi)].

    Les cartes montrent tour à tour le pseudo et le nom du Brawler au même endroit.
    """
    connus = noms_brawlers()
    cartes, sans_nouveau = [], 0
    complete = lambda c: sum(c["brawler"].values()) >= 2 and sum(c["pseudo"].values()) >= 2
    # une image sur quatre d'abord, puis les autres : on s'arrête dès que tout est lu deux fois
    for vue in [v for k in (0, 2, 1, 3) for v in vues[k::4]]:
        finies = sum(map(complete, cartes))
        if finies >= 10 or sans_nouveau >= 7:
            break
        grand = cv2.resize(vue, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        for boite, texte, _ in (_ocr()(grand)[0] or []):
            x, y = boite[0][0] / 2, boite[0][1] / 2
            if not 200 < y < 530 or len(texte) < 2:
                continue
            c = min((c for c in cartes if abs(c["x"] - x) < 80 and abs(c["y"] - y) < 28),
                    key=lambda c: abs(c["x"] - x), default=None)
            if c is None:
                cartes.append(c := dict(x=x, y=y, brawler=Counter(), pseudo=Counter()))
            proche = max(connus, key=lambda n: ressemble(n, texte))
            if ressemble(proche, texte) >= .88:
                c["brawler"][connus[proche]] += 1
            else:
                c["pseudo"][texte] += 1
        sans_nouveau = 0 if sum(map(complete, cartes)) > finies else sans_nouveau + 1
    cartes = [c for c in cartes if c["brawler"] and c["pseudo"]]
    if not cartes:
        return []
    haut = min(c["y"] for c in cartes)
    moi = min((c for c in cartes if c["y"] < haut + 80), key=lambda c: c["x"])
    return [(list(c["pseudo"]), c["brawler"].most_common(1)[0][0], c is moi) for c in cartes]


def brawler_de(lectures, table, seuil=.62):
    """Le Brawler dont le pseudo ressemble le plus à ce qui est lu sur la plaque."""
    notes = Counter()
    for texte in lectures:
        if len(texte) < 3:
            continue
        for pseudos, brawler, moi in table:
            if not moi:
                notes[(brawler, pseudos[0])] += max(ressemble(texte, p) for p in pseudos)
    if not notes:
        return None, 0.0
    (brawler, _), total = notes.most_common(1)[0]
    note = total / sum(len(t) >= 3 for t in lectures)
    return (brawler, note) if note >= seuil else (None, note)

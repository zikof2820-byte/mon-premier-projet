"""Trouve les projectiles : ce qui file vite et tout droit une fois la caméra compensée.

Deuxième passage sur la vidéo, après le suivi des unités. On ne connaît pas la forme des tirs,
qui change avec chaque Brawler, mais leur mouvement et leur camp : dans la première vidéo, les
tirs du joueur sont bleu vif et ceux des ennemis rouge vif. À revérifier sur d'autres vidéos.
"""
import multiprocessing
from collections import deque

import cv2
import numpy as np

import machine
from extraire import images
from suivre import vers_ecran, vers_sol

VITESSE = (4, 22)        # cases par seconde, d'une image à la suivante
MOYENNE = (6.5, 17)      # sur tout le trajet : les tirs mesurés vont de 8 à 16
INTERFACE = ((0, 0, 420, 45), (0, 45, 345, 142), (1080, 195, 1167, 265))
SUPER = (845, 365, 965, 495)

PLAQUE = (30, 12, 42)       # au-dessus, au-dessous et de chaque côté du haut de la barre
TAILLE = {("moi", "moi"): (52, 42), ("allie", "moi"): (52, 42), ("moi", "ennemi"): (40, 36), ("ennemi", "ennemi"): (36, 34),     # corps cachés, en pixels
          ("mort", "moi"): (0, 0), ("mort", "ennemi"): (85, 75)}


def _decalage(cam_de, cam_vers):
    """Transformation d'image qui amène la vue `cam_de` sur la vue `cam_vers`."""
    p = np.float32([[200, 60], [1100, 60], [1100, 560], [200, 560]])
    X, Y = vers_sol(p[:, 0], p[:, 1])
    x, y = vers_ecran(X + cam_de[0] - cam_vers[0], Y + cam_de[1] - cam_vers[1])
    return cv2.getPerspectiveTransform(p, np.float32(np.stack([x, y], 1)))


def _cacher(m, zone, barres, camp):
    """Interface, boutons, plaques et corps des unités : ils bougent mais ne sont pas des tirs."""
    m[:, :zone[0] + 14] = 0
    m[:, zone[1] - 14:] = 0
    for x0, y0, x1, y1 in INTERFACE + ((SUPER,) if camp == "moi" else ()):
        m[y0:y1, x0:x1] = 0
    for x, y, type_ in barres:
        x, y = int(x), int(y)
        if type_ != "mort":
            a, b, l = (46, 20, 62) if camp == "moi" else PLAQUE
            m[max(0, y - a):y + b, max(0, x - l):x + l] = 0
        cv2.ellipse(m, (x, y + (50 if type_ != "caisse" else 38)), TAILLE.get((type_, camp), (40, 38)), 0, 0, 360, 0, -1)
    return m


def _ecart(image, autre, cam_de, cam_vers, y0, y1):
    """Différence avec une autre image une fois la caméra compensée, sur les lignes utiles seulement."""
    m = np.float64([[1, 0, 0], [0, 1, -y0], [0, 0, 1]]) @ _decalage(cam_de, cam_vers)
    vue = cv2.warpPerspective(autre, m, (image.shape[1], y1 - y0), borderMode=cv2.BORDER_REPLICATE)
    return _plus_grand(cv2.absdiff(image[y0:y1], cv2.blur(vue, (3, 3))))


def _plus_grand(d):
    """Le plus grand écart des trois couleurs : bien plus rapide que d.max(axis=2)."""
    a, b, c = cv2.split(d)
    return cv2.max(cv2.max(a, b), c)


def taches(avant, image, apres, cams, zone, barres):
    """Zones différentes à la fois de l'image d'avant et de celle d'après."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    entre = lambda bas, haut: cv2.inRange(hsv, bas, haut)
    # les boutons rouges et bleus suivent les pouces : grands disques de couleur unie
    pouce = entre((106, 216, 0), (116, 255, 255)) | entre((174, 191, 0), (180, 255, 224)) | entre((0, 191, 0), (4, 255, 224))
    pouce = cv2.dilate(cv2.morphologyEx(pouce, cv2.MORPH_OPEN, np.ones((15, 15), np.uint8)), np.ones((41, 41), np.uint8))
    # tir ennemi : halo rose à rouge, et souvent un coeur blanc qui ne compte que s'il touche ce halo
    halo = entre((150, 75, 175), (180, 255, 255)) | entre((0, 75, 175), (8, 255, 255))
    coeur = entre((0, 0, 225), (180, 74, 255)) & cv2.dilate(halo, np.ones((9, 9), np.uint8))
    teintes = {"moi": entre((97, 131, 171), (126, 255, 255)), "ennemi": halo | coeur}
    # ce qui reste à la même place sur l'écran, sans compenser la caméra, est un bouton ou un texte
    fixe = cv2.min(_plus_grand(cv2.absdiff(image, avant)), _plus_grand(cv2.absdiff(image, apres)))
    garde = (fixe >= 12).astype(np.uint8) * 255 & ~pouce
    for camp, m in teintes.items():
        m &= garde
        m[380:, :260] = 0
        _cacher(m, zone, barres, camp)
    lignes = np.nonzero((teintes["moi"] | teintes["ennemi"]).any(axis=1))[0]
    if not len(lignes):
        return []
    y0, y1 = int(lignes[0]), int(lignes[-1]) + 1
    lisse = cv2.blur(image, (3, 3))
    d = cv2.min(_ecart(lisse, avant, cams[0], cams[1], y0, y1), _ecart(lisse, apres, cams[2], cams[1], y0, y1))
    bouge = (d > 30).astype(np.uint8) * 255
    rond = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    out = []
    for camp, m in teintes.items():
        brut = m[y0:y1] & bouge
        plein = cv2.morphologyEx(brut, cv2.MORPH_CLOSE, rond)
        n, _, st, _ = cv2.connectedComponentsWithStats(plein)
        for k in range(1, n):
            x, y, w, g, aire = st[k]
            if aire < 25 or w > 260 or g > 260:
                continue
            ys, xs = np.nonzero(brut[y:y + g, x:x + w])
            if len(xs) >= 25:
                out.append((float(x + xs.mean()), float(y0 + y + ys.mean()), int(len(xs)), camp))
    return out


def _taches_du_lot(lot):
    """`lot` : images qui se suivent, avec caméra et barres de chacune."""
    cv2.setNumThreads(1)
    zone, vues = lot
    return {b[0]: taches(a[1], b[1], c[1], (a[2], b[2], c[2]), zone, b[3]) for a, b, c in zip(vues, vues[1:], vues[2:])}


def _lots(vues, zone, taille=12):
    """Découpe avec deux images communes entre lots voisins : chaque image a son avant et son après."""
    lot = []
    for v in vues:
        lot.append(v)
        if len(lot) == taille:
            yield zone, lot
            lot = lot[-2:]
    if len(lot) > 2:
        yield zone, lot


def en_avance(equipe, travail, lots, reserve):
    """Donne du travail d'avance à l'équipe, mais pas trop : chaque image attend en mémoire."""
    attente = deque()
    for lot in lots:
        attente.append((lot, equipe.apply_async(travail, (lot,))))
        if len(attente) >= reserve:
            lot, r = attente.popleft()
            yield lot, r.get()
    while attente:
        lot, r = attente.popleft()
        yield lot, r.get()


def relier(par_image, cams, cadence):
    """Enchaîne les taches qui avancent en ligne droite à vitesse de projectile."""
    ouverts, finis = [], []
    for n in sorted(par_image):
        pts = []
        for x, y, aire, camp in par_image[n]:
            X, Y = vers_sol(x, y)
            pts.append(dict(p=np.array([X, Y]) + cams[n], ecran=(x, y), aire=aire, camp=camp))
        libres = set(range(len(pts)))
        for t in sorted(ouverts, key=lambda t: -len(t["pts"])):
            dt = (n - t["n"][-1]) / cadence
            choix = None
            for j in libres:
                if pts[j]["camp"] != t["pts"][0]["camp"]:
                    continue
                d = pts[j]["p"] - t["pts"][-1]["p"]
                v = d / dt
                if not VITESSE[0] <= np.hypot(*v) <= VITESSE[1]:
                    continue
                if len(t["pts"]) == 1:
                    cout = 1 + np.hypot(*v) / 30
                else:
                    v0 = (t["pts"][-1]["p"] - t["pts"][0]["p"]) / ((t["n"][-1] - t["n"][0]) / cadence)
                    ecart = np.hypot(*(v - v0)) / np.hypot(*v0)
                    if ecart > .45:
                        continue
                    cout = ecart
                if choix is None or cout < choix[0]:
                    choix = (cout, j)
            if choix:
                libres.discard(choix[1])
                t["pts"].append(pts[choix[1]])
                t["n"].append(n)
        for j in libres:
            ouverts.append(dict(pts=[pts[j]], n=[n]))
        finis += [t for t in ouverts if n - t["n"][-1] > 4]
        ouverts = [t for t in ouverts if n - t["n"][-1] <= 4]
    return finis + ouverts


def droit(t, minimum=4):
    if len(t["pts"]) < minimum:
        return False
    p = np.array([q["p"] for q in t["pts"]])
    corde = np.hypot(*(p[-1] - p[0]))
    chemin = np.hypot(*np.diff(p, axis=0).T).sum()
    return corde >= 1.0 and corde / chemin > .93


def terrain_de_jeu(analyse, marge=2.):
    """Contour, élargi, des endroits où des Brawlers ont marché : au-delà, ce qui bouge est du décor animé."""
    p = np.float32([[m["x"], m["y"]] for u in analyse["unites"] for m in u["vus"] if m["mode"] == "barre"])
    if len(p) < 50:
        return lambda q: True
    contour = cv2.convexHull(p)
    return lambda q: cv2.pointPolygonTest(contour, (float(q[0]), float(q[1])), True) > -marge


def trouver(chemin, analyse):
    """Rend les tirs : image de début et de fin, trajet sur la carte, tireur probable."""
    cams = {e["image"]: np.array(e["camera"]) for e in analyse["etat"]}
    barres, sols = {}, {}
    for u in analyse["unites"]:
        for m in u["vus"]:
            barres.setdefault(m["image"], []).append((*m["barre"], u["type"]))
            if u["type"] != "caisse":
                sols.setdefault(m["image"], []).append((u["id"], u["type"], np.array([m["x"], m["y"]])))
    ns = sorted(cams)
    for u in analyse["unites"]:     # quand un ennemi est éliminé, un grand halo rose se referme sur place
        d = u["vus"][-1]
        for n in ns if u["type"] == "ennemi" else ():
            if 0 < n - d["image"] <= .75 * analyse["cadence"]:
                x, y = vers_ecran(d["x"] - cams[n][0], d["y"] - cams[n][1])
                barres.setdefault(n, []).append((float(x), float(y) - 66, "mort"))
    q = machine.equipiers()
    vues = ((n, i, cams[n], barres.get(n, [])) for n, _, i in images(chemin, voulues=set(ns)))
    par_image = {}
    with multiprocessing.get_context("spawn").Pool(q) as equipe:
        for _, r in en_avance(equipe, _taches_du_lot, _lots(vues, analyse["zone"]), q + 1):
            par_image.update(r)
    tirs = []
    dedans = terrain_de_jeu(analyse) if analyse.get("mode") == "3 contre 3" else lambda q: True
    for t in relier(par_image, cams, analyse["cadence"]):
        if not droit(t) or (len(t["n"]) == 4 and (t["n"][-1] - t["n"][0]) / analyse["pas"] > 4):
            continue        # courbe, ou quatre points seulement et en pointillé : pas un projectile
        a, b = t["pts"][0]["p"], t["pts"][-1]["p"]
        duree = (t["n"][-1] - t["n"][0]) / analyse["cadence"]
        if not MOYENNE[0] <= np.hypot(*(b - a)) / duree <= MOYENNE[1]:
            continue
        if not dedans((a + b) / 2):
            continue
        sens = (b - a) / np.hypot(*(b - a))
        camp, tireur = t["pts"][0]["camp"], None
        for id_, type_, p in sols.get(t["n"][0], []):
            if (type_ == "ennemi") != (camp == "ennemi"):
                continue
            # derrière le projectile, presque dans l'axe
            r = a - p
            recul, cote = float(r @ sens), float(abs(r[0] * sens[1] - r[1] * sens[0]))
            if -.6 < recul < 8 and cote < 1.3 and (tireur is None or recul + 2 * cote < tireur[0]):
                tireur = (recul + 2 * cote, id_, type_)
        if camp == "moi" and tireur and tireur[2] == "allie":
            camp = "allie"          # mes tirs et ceux de mes alliés ont la même couleur
        tirs.append(dict(debut=t["n"][0], fin=t["n"][-1], camp=camp, tireur=tireur[1] if tireur else None,
                         vitesse=round(float(np.hypot(*(b - a)) / duree), 1), aire=int(np.median([p["aire"] for p in t["pts"]])),
                         trajet=[[n, *(round(float(v), 1) for v in p["ecran"]), *(round(float(v), 2) for v in p["p"])] for n, p in zip(t["n"], t["pts"])]))
    return sorted(tirs, key=lambda t: t["debut"])


def stable(valeurs, rayon=5):
    """Valeur la plus fréquente autour de chaque instant : efface les clignotements."""
    out = []
    for k in range(len(valeurs)):
        v = [x for x in valeurs[max(0, k - rayon):k + rayon + 1] if x is not None]
        out.append(max(set(v), key=v.count) if v else (out[-1] if out else None))
    return out


def attaques_du_joueur(analyse):
    """Mes attaques, même à bout portant : une munition de moins, ou le Super qui s'éteint."""
    moi = next((u for u in analyse["unites"] if u["type"] == "moi"), None)
    if moi is None:
        return []
    lus = [(m["image"], m["munitions"]) for m in moi["vus"] if m["munitions"] is not None]
    seconde = analyse["cadence"]
    out = []
    paliers = []            # [valeur, première image, dernière image]
    for n, v in zip([n for n, _ in lus], stable([v for _, v in lus], 3)):
        if paliers and paliers[-1][0] == v:
            paliers[-1][2] = n
        else:
            paliers.append([v, n, n])
    # recharger prend plus d'une seconde : un creux plus court est une erreur de lecture
    k = 1
    while k < len(paliers) - 1:
        a, b, c = paliers[k - 1:k + 2]
        if b[0] < a[0] <= c[0] and c[1] - b[1] < .8 * seconde:
            paliers[k - 1:k + 2] = [[c[0], a[1], c[2]]]
            k = max(1, k - 1)
        else:
            k += 1
    for a, b in zip(paliers, paliers[1:]):
        for i in range(a[0] - b[0]):    # barre illisible entre les deux : tirs répartis dans l'intervalle
            n = b[1] if b[1] - a[2] < 12 else round(a[2] + (b[1] - a[2]) * i / (a[0] - b[0]))
            out.append(dict(image=n, sorte="tir", exact=b[1] - a[2] < 12))
    etats = [(e["image"], e["super"]) for e in analyse["etat"] if e["super"] is not None]
    pret = stable([p for _, p in etats], 8)
    out += [dict(image=n, sorte="super", exact=True) for a, b, (n, _) in zip(pret, pret[1:], etats[1:]) if a and not b]
    return sorted(out, key=lambda e: e["image"])


def barre_d_accord(vus, a, b):
    """Une grosse perte doit aussi raccourcir la barre ; sinon c'est le nombre qui est mal lu."""
    avant = [m["part"] for m in vus if m["part"] is not None and a[2] - 40 <= m["image"] <= a[2]][-7:]
    apres = [m["part"] for m in vus if m["part"] is not None and b[1] <= m["image"] <= b[1] + 60][:15]
    if len(avant) < 3 or len(apres) < 3 or np.median(avant) < .05:
        return True
    perte = (a[0] - b[0]) / a[0] * np.median(avant)     # en part de barre
    return perte < .12 or np.median(avant) - np.min(apres) > .4 * perte


def _fin_du_creux(paliers, k, avant, duree):
    """Si un creux trop bref pour être vrai commence en k, l'indice du palier qui le suit."""
    for j in range(k + 1, len(paliers)):
        if paliers[j][1] - paliers[k][1] >= duree:
            return None
        if paliers[j][0] <= avant and paliers[j][0] - max(p[0] for p in paliers[k:j]) > .25 * avant:
            return j
    return None


def sans_creux(paliers, duree):
    """Ma vie ne remonte pas d'un quart en une seconde : un tel creux est un nombre à moitié caché
    (« 142 » pour « 10742 »). On garde l'instant de la baisse et la valeur lue juste après."""
    out, k = [], 0
    while k < len(paliers):
        vie, debut, fin = paliers[k]
        if out and vie < out[-1][0] and (j := _fin_du_creux(paliers, k, out[-1][0], duree)):
            vie, _, fin = paliers[k := j]
        if out and out[-1][0] == vie:
            out[-1][2] = fin
        else:
            out.append([vie, debut, fin])
        k += 1
    return out


def coups_recus(analyse, tirs=()):
    """Quand ma vie baisse : l'instant, la perte et, si on l'a vu arriver, le tir qui m'a touché.
    Sert aussi pour les tirs à bout portant, qui n'ont pas le temps d'être vus en vol."""
    moi = next((u for u in analyse["unites"] if u["type"] == "moi"), None)
    if moi is None:
        return []
    seconde, paliers = analyse["cadence"], []           # [vie, première image, dernière image]
    for m in moi["vus"]:
        if m["vie"] is None:
            continue
        if paliers and paliers[-1][0] == m["vie"]:
            paliers[-1][2] = m["image"]
        else:
            paliers.append([m["vie"], m["image"], m["image"]])
    paliers = sans_creux(paliers, 1.2 * seconde)
    # un creux bref qui revient exactement à la valeur d'avant est une erreur de lecture
    k = 1
    while k < len(paliers) - 1:
        a, b, c = paliers[k - 1:k + 2]
        if a[0] == c[0] and c[1] - b[1] < 1.2 * seconde:
            paliers[k - 1:k + 2] = [[a[0], a[1], c[2]]]
            k = max(1, k - 1)
        else:
            k += 1
    out = []
    for a, b in zip(paliers, paliers[1:]):
        if b[0] >= a[0] or b[1] - a[2] > seconde:       # vie qui remonte, ou coupure de la vidéo
            continue
        if not barre_d_accord(moi["vus"], a, b):
            continue
        tir = None
        for j, t in enumerate(tirs):
            if t["camp"] == "ennemi" and -.1 * seconde <= b[1] - t["fin"] <= .35 * seconde:
                tir = j
        out.append(dict(image=b[1], perte=a[0] - b[0], tir=tir))
    return out

"""Trouve les projectiles : ce qui file vite et tout droit une fois la caméra compensée.

Deuxième passage sur la vidéo, après le suivi des unités. On ne connaît pas la forme des tirs,
qui change avec chaque Brawler, mais leur mouvement et leur camp : dans la première vidéo, les
tirs du joueur sont bleu vif et ceux des ennemis rouge vif. À revérifier sur d'autres vidéos.
"""
import multiprocessing
import os

import cv2
import numpy as np

from extraire import images
from suivre import vers_ecran, vers_sol

VITESSE = (4, 17)        # cases par seconde, d'une image à la suivante
MOYENNE = (6.5, 14)      # sur tout le trajet : les tirs mesurés vont de 8 à 11
INTERFACE = ((0, 0, 420, 45), (0, 45, 300, 142), (845, 365, 965, 495), (1080, 195, 1167, 265))


def _decalage(cam_de, cam_vers):
    """Transformation d'image qui amène la vue `cam_de` sur la vue `cam_vers`."""
    p = np.float32([[200, 60], [1100, 60], [1100, 560], [200, 560]])
    X, Y = vers_sol(p[:, 0], p[:, 1])
    x, y = vers_ecran(X + cam_de[0] - cam_vers[0], Y + cam_de[1] - cam_vers[1])
    return cv2.getPerspectiveTransform(p, np.float32(np.stack([x, y], 1)))


def _cacher(m, zone, barres):
    """Interface, boutons, plaques et corps des unités : ils bougent mais ne sont pas des tirs."""
    m[:, :zone[0] + 14] = 0
    m[:, zone[1] - 14:] = 0
    for x0, y0, x1, y1 in INTERFACE:
        m[y0:y1, x0:x1] = 0
    for x, y, type_ in barres:
        x, y = int(x), int(y)
        m[max(0, y - 46):y + 20, max(0, x - 62):x + 62] = 0
        cv2.ellipse(m, (x, y + (50 if type_ != "caisse" else 38)), (52, 42) if type_ == "moi" else (40, 38), 0, 0, 360, 0, -1)
    return m


def taches(avant, image, apres, cams, zone, barres):
    """Zones différentes à la fois de l'image d'avant et de celle d'après."""
    h, l = image.shape[:2]
    d = []
    for autre, cam in ((avant, cams[0]), (apres, cams[2])):
        vue = cv2.warpPerspective(autre, _decalage(cam, cams[1]), (l, h), borderMode=cv2.BORDER_REPLICATE)
        d.append(cv2.absdiff(cv2.blur(image, (3, 3)), cv2.blur(vue, (3, 3))).max(axis=2))
    bouge = np.minimum(*d) > 30
    t, s, v = cv2.split(cv2.cvtColor(image, cv2.COLOR_BGR2HSV))
    # les boutons rouges et bleus suivent les pouces : grands disques de couleur unie
    pouce = (((t >= 106) & (t <= 116) & (s > 215)) | (((t >= 174) | (t <= 4)) & (s > 190) & (v < 225))).astype(np.uint8)
    pouce = cv2.dilate(cv2.morphologyEx(pouce, cv2.MORPH_OPEN, np.ones((15, 15), np.uint8)), np.ones((41, 41), np.uint8))
    rond = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    out = []
    for camp, teinte in (("moi", (t >= 97) & (t <= 126) & (s > 130) & (v > 170)),
                         ("ennemi", ((t >= 165) | (t <= 9)) & (s > 135) & (v > 185))):
        m = ((bouge & teinte) * 255).astype(np.uint8)
        m[pouce > 0] = 0
        m[380:, :260] = 0
        m = _cacher(m, zone, barres)
        brut = m.copy()
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, rond)
        n, _, st, _ = cv2.connectedComponentsWithStats(m)
        for k in range(1, n):
            x, y, w, g, _ = st[k]
            ys, xs = np.nonzero(brut[y:y + g, x:x + w])
            if len(xs) >= 25 and w <= 260 and g <= 260:
                out.append((float(x + xs.mean()), float(y + ys.mean()), int(len(xs)), camp))
    return out


def _troncon(args):
    chemin, numeros, cams, barres, zone = args
    cv2.setNumThreads(1)
    vues, out = {}, {}
    ordre = sorted(numeros)
    for n, _, i in images(chemin, voulues=set(ordre)):
        vues[n] = i
        k = ordre.index(n)
        if k >= 2:
            a, b, c = ordre[k - 2:k + 1]
            out[b] = taches(vues[a], vues[b], vues[c], (cams[a], cams[b], cams[c]), zone, barres.get(b, []))
            vues.pop(a)
    return out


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


def trouver(chemin, analyse):
    """Rend les tirs : image de début et de fin, trajet sur la carte, tireur probable."""
    cams = {e["image"]: np.array(e["camera"]) for e in analyse["etat"]}
    barres, sols = {}, {}
    for u in analyse["unites"]:
        for m in u["vus"]:
            barres.setdefault(m["image"], []).append((*m["barre"], u["type"]))
            if u["type"] != "caisse":
                sols.setdefault(m["image"], []).append((u["id"], u["type"] == "moi", np.array([m["x"], m["y"]])))
    ns = sorted(cams)
    q = os.cpu_count()
    part = len(ns) // q + 1
    lots = [ns[max(0, k * part - 1):(k + 1) * part + 1] for k in range(q)]
    lots = [(str(chemin), l, {n: cams[n] for n in l}, {n: barres.get(n, []) for n in l}, analyse["zone"]) for l in lots if len(l) > 2]
    with multiprocessing.get_context("spawn").Pool(q) as equipe:
        par_image = {}
        for r in equipe.map(_troncon, lots):
            par_image.update(r)
    tirs = []
    for t in relier(par_image, cams, analyse["cadence"]):
        if not droit(t):
            continue
        a, b = t["pts"][0]["p"], t["pts"][-1]["p"]
        duree = (t["n"][-1] - t["n"][0]) / analyse["cadence"]
        if not MOYENNE[0] <= np.hypot(*(b - a)) / duree <= MOYENNE[1]:
            continue
        sens = (b - a) / np.hypot(*(b - a))
        camp, tireur = t["pts"][0]["camp"], None
        for id_, moi, p in sols.get(t["n"][0], []):
            if moi != (camp == "moi"):
                continue
            # derrière le projectile, presque dans l'axe
            r = a - p
            recul, cote = float(r @ sens), float(abs(r[0] * sens[1] - r[1] * sens[0]))
            if -.6 < recul < 8 and cote < 1.3 and (tireur is None or recul + 2 * cote < tireur[0]):
                tireur = (recul + 2 * cote, id_)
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

"""Vidéo annotée d'une analyse : python3 rapport.py ma-video.mp4 --nom partie-1

À gauche la partie, à droite ce que le système en a compris. Les pseudos repérés sont brouillés ;
une unité que le système a manquée peut garder le sien : à relire avant tout partage.
"""
import argparse
import json
import shutil
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import score
from extraire import images
from terrain import case_de, place_de, scene_de, terrain_en

ICI = Path(__file__).parent
COULEUR = dict(moi=(90, 230, 90), allie=(255, 200, 70), ennemi=(80, 80, 255), caisse=(60, 170, 255))    # bleu, vert, rouge
SOL = {".": (52, 57, 68), "#": (150, 120, 88), "~": (48, 104, 190), "b": (52, 122, 66)}    # rouge, vert, bleu
PANNEAU, CASE = 380, 17                 # largeur du panneau, pixels par case sur la carte


def brouiller(image, x0, y0, x1, y1):
    h, l = image.shape[:2]
    x0, x1, y0, y1 = max(0, int(x0)), min(l, int(x1)), max(0, int(y0)), min(h, int(y1))
    if x1 - x0 > 4 and y1 - y0 > 4:
        petit = cv2.resize(image[y0:y1, x0:x1], (max(1, (x1 - x0) // 14), 1), interpolation=cv2.INTER_AREA)
        image[y0:y1, x0:x1] = cv2.resize(petit, (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR)


def masquer_pseudos(image, zone, barres, deux_cotes=False):
    """Le bandeau des éliminations (des deux côtés quand il y a deux équipes) et la ligne de nom au-dessus de chaque barre connue."""
    brouiller(image, zone[0], 66, 360, 142)
    if deux_cotes:
        brouiller(image, 1280 - 360, 66, zone[1], 142)
    for x, y in barres:
        brouiller(image, x - 74, y - 34, x + 74, y - 13)


def nom_de(u):
    if u["type"] == "caisse":
        return "Coffre-fort" if u.get("coffre") else "Caisse"
    if u["type"] == "allie":
        return "Allié"
    return ("Moi : " if u["type"] == "moi" else "") + (u["brawler"] or "Brawler inconnu")


def _police(taille):
    return ImageFont.truetype(str(ICI / "police/LilitaOne-Regular.ttf"), taille)


def panneau(analyse, n, e, vus, tirs, attaques, h):
    im = Image.new("RGB", (PANNEAU, h), (24, 26, 32))
    d = ImageDraw.Draw(im)
    titre, texte = _police(22), _police(16)
    d.text((16, 12), "CE QUE LE SYSTÈME VOIT", font=titre, fill=(255, 255, 255))
    camps = e.get("equipes")
    suite = f"Debout : {sum(camps['nous'])} contre {sum(camps['eux'])}" if camps else f"Brawlers restants : {e['restants'] or '?'}"
    if analyse.get("score"):
        dit = lambda v: "?" if v is None else f"{v} %" if analyse["score"] == "pourcent" else str(v)
        nous, eux = (dit(score.a_l_instant(p, e["t"])) for p in analyse["_paliers"].values())
        suite = score.TITRE[analyse["score"]] + f" : {nous} contre {eux}"
    elif analyse.get("mode") == "3 contre 3" and not camps:
        suite = "Score : pas lu"
    d.text((16, 42), f"{e['t']:.1f} s   {suite}" + ("   (éliminé)" if e.get("elimine") else ""), font=texte, fill=(190, 195, 205))
    # carte vue du dessus, centrée sur le joueur
    x0, y0, l, g = 16, 70, PANNEAU - 32, 220
    d.rectangle((x0, y0, x0 + l, y0 + g), fill=(38, 42, 50))
    moi = next((m for u, m in vus if u["type"] == "moi"), None)
    centre = (moi["x"], moi["y"]) if moi else tuple(e["camera"])
    ecran = lambda x, y: (x0 + l / 2 + (x - centre[0]) * CASE, y0 + g / 2 + (y - centre[1]) * CASE)
    dedans = lambda p: x0 + 6 < p[0] < x0 + l - 6 and y0 + 6 < p[1] < y0 + g - 6
    rvb = lambda t: COULEUR[t][::-1]
    scene = scene_de(analyse.get("terrain", ()), n)
    if scene:
        i0, j0 = case_de(scene, *centre, n)
        for j in range(j0 - 8, j0 + 9):
            for i in range(i0 - 12, i0 + 13):
                lettre = terrain_en(scene, i, j)
                if lettre != "?":
                    a, b = ecran(*place_de(scene, i, j, n))
                    bout = [max(x0, a - CASE / 2), max(y0, b - CASE / 2), min(x0 + l, a + CASE / 2), min(y0 + g, b + CASE / 2)]
                    if bout[0] < bout[2] and bout[1] < bout[3]:
                        d.rectangle(bout, fill=SOL[lettre])
    for t in tirs:
        pts = [p for p in (ecran(q[3], q[4]) for q in t["trajet"] if q[0] <= n) if dedans(p)]
        if len(pts) > 1:
            d.line(pts, fill=(255, 130, 130) if t["camp"] == "ennemi" else (110, 170, 255), width=4)
    for u, m in vus:
        trace = [p for p in (ecran(v["x"], v["y"]) for v in u["vus"] if n - 60 <= v["image"] <= n) if dedans(p)]
        if u["type"] != "caisse" and len(trace) > 1:
            d.line(trace, fill=tuple(c // 2 for c in rvb(u["type"])), width=2)
        p = ecran(m["x"], m["y"])
        if dedans(p):
            r = 5 if u["type"] == "caisse" else 7
            (d.rectangle if u["type"] == "caisse" else d.ellipse)((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=rvb(u["type"]))
    y = y0 + g + 14
    for u, m in sorted(vus, key=lambda c: ("moi", "allie", "ennemi", "caisse").index(c[0]["type"]))[:7]:
        d.text((16, y), nom_de(u), font=texte, fill=rvb(u["type"]))
        d.text((190, y), f"{m['vie'] or '?'} PV", font=texte, fill=(255, 255, 255))
        if m["cubes"]:
            d.text((282, y), f"{m['cubes']} cube{'s' if m['cubes'] > 1 else ''}", font=texte, fill=(150, 235, 150))
        y += 24
    if moi:
        balles = "?" if moi["munitions"] is None else moi["munitions"]
        super_ = {True: "prêt", False: "en charge", None: "?"}[e["super"]]
        d.text((16, h - 74), f"Munitions : {balles}     Super : {super_}", font=texte, fill=(255, 200, 90))
    recentes = [a for a in attaques if 0 <= n - a["image"] <= 30]
    if recentes:
        d.text((16, h - 42), "SUPER UTILISÉ" if recentes[-1]["sorte"] == "super" else "TIR DU JOUEUR", font=titre, fill=(110, 170, 255))
    return cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)


def dessiner(image, analyse, n, e, vus, tirs, attaques):
    masquer_pseudos(image, analyse["zone"], [m["barre"] for _, m in vus], analyse.get("mode") == "3 contre 3")
    for t in tirs:
        pts = np.array([[q[1], q[2]] for q in t["trajet"] if q[0] <= n], np.int32)
        c = (60, 60, 255) if t["camp"] == "ennemi" else (255, 170, 60)
        cv2.circle(image, tuple(int(v) for v in pts[-1]), 34, c, 2, cv2.LINE_AA)
    for u, m in vus:
        x, y = (int(v) for v in m["pieds"])
        cv2.ellipse(image, (x, y), (40, 30), 0, 0, 360, COULEUR[u["type"]], 1 if m["mode"] == "estime" else 3, cv2.LINE_AA)
    a, b = analyse["zone"]
    jeu = image[:, a:b]
    return np.hstack([jeu, panneau(analyse, n, e, vus, tirs, attaques, jeu.shape[0])])


class _Ffmpeg:
    def __init__(self, sortie, l, h, cadence):
        self.p = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{l}x{h}", "-r", f"{cadence:.3f}",
             "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
             str(sortie)], stdin=subprocess.PIPE)

    def ajouter(self, vue):
        self.p.stdin.write(vue.tobytes())

    def finir(self):
        self.p.stdin.close()
        if self.p.wait():
            raise RuntimeError("ffmpeg n'a pas pu écrire la vidéo")


class _Simple:
    """Sans ffmpeg : OpenCV écrit la vidéo lui-même, le fichier est seulement plus gros."""

    def __init__(self, sortie, l, h, cadence):
        self.v = cv2.VideoWriter(str(sortie), cv2.VideoWriter_fourcc(*"mp4v"), cadence, (l, h))
        if not self.v.isOpened():
            raise RuntimeError("Impossible d'écrire la vidéo annotée")

    def ajouter(self, vue):
        self.v.write(vue)

    def finir(self):
        self.v.release()


def rapport(chemin, analyse, sortie, seulement=None):
    etat = {e["image"]: e for e in analyse["etat"]}
    analyse = analyse | dict(_paliers=score.paliers(analyse))
    par_image = {}
    for u in analyse["unites"]:
        for m in u["vus"]:
            par_image.setdefault(m["image"], []).append((u, m))
    encodeur = None
    for n, _, image in images(chemin, voulues=set(seulement or etat) & set(etat)):
        tirs = [t for t in analyse["tirs"] if t["debut"] <= n <= t["fin"] + 2]
        vue = dessiner(image, analyse, n, etat[n], par_image.get(n, []), tirs, analyse["attaques"])
        if seulement:
            cv2.imwrite(str(Path(sortie).with_suffix("")) + f"-{n}.png", vue)
            continue
        if encodeur is None:
            h, l = vue.shape[0] // 2 * 2, vue.shape[1] // 2 * 2
            cadence = analyse["cadence"] / analyse["pas"]
            encodeur = _Ffmpeg(sortie, l, h, cadence) if shutil.which("ffmpeg") else _Simple(sortie, l, h, cadence)
        encodeur.ajouter(vue[:h, :l])
    if encodeur:
        encodeur.finir()


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("video"); a.add_argument("--nom", default="partie-1"); a.add_argument("--images", type=int, nargs="*")
    o = a.parse_args()
    dossier = ICI / "sorties" / o.nom
    rapport(o.video, json.loads((dossier / "analyse.json").read_text(encoding="utf-8")), dossier / "rapport.mp4", o.images)
    print(dossier / "rapport.mp4")

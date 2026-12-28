"""Vidéo -> images redressées, en 1280 px de large. Rien n'est envoyé nulle part."""
from functools import lru_cache

import cv2
import numpy as np

LARGEUR, HAUTEUR = 1280, 592


def redresser(image):
    """Les enregistrements d'iPhone peuvent arriver debout : on remet le jeu à l'horizontale."""
    return cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE) if image.shape[0] > image.shape[1] else image


@lru_cache(maxsize=8)
def cadrage(chemin):
    """(debout ?, haut, bas, milieu) du jeu dans la vidéo. Une vidéo verticale est soit une partie
    filmée debout, soit une partie à l'endroit mais rognée : dans ce cas les barres de vie sont droites."""
    video = cv2.VideoCapture(chemin)
    total = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
    vues = []
    for f in np.linspace(.08, .9, 16):
        video.set(cv2.CAP_PROP_POS_FRAMES, int(f * total))
        bon, image = video.read()
        if bon:
            vues.append(image)
    video.release()
    if not vues:
        raise SystemExit(f"Vidéo illisible : {chemin}")
    h, l = vues[0].shape[:2]
    debout = h > l and _bandes_noires(vues, 0)[0] == 0 and _traits(vues, 0) > _traits(vues, 1)
    if debout:
        vues = [redresser(v) for v in vues]
        h, l = l, h
    haut, bas = _bandes_noires(vues, 1)
    gauche, droite = _bandes_noires(vues, 0)
    return debout, haut, bas, (gauche + droite) / 2 if h < l else l / 2


def _bandes_noires(vues, axe):
    """Début et fin de la plus grande partie éclairée, en lignes (axe 1) ou en colonnes (axe 0).

    Une légende ou un logo posé sur la bande noire est séparé du jeu par du noir : il est laissé de côté."""
    clair = np.median([v.max(axis=2).mean(axis=axe) for v in vues], axis=0) > 25
    bords = np.flatnonzero(np.diff(np.r_[0, clair.astype(int), 0])).reshape(-1, 2)
    if not len(bords):
        return 0, len(clair)
    bouts = [list(bords[0])]
    for a, b in bords[1:]:
        if a - bouts[-1][1] <= len(clair) // 100:        # un trait sombre dans le jeu
            bouts[-1][1] = b
        else:
            bouts.append([a, b])
    a, b = max(bouts, key=lambda x: x[1] - x[0])
    return int(a), int(b)


def _traits(vues, axe):
    """Quantité de longs traits verts ou rouges dans un sens : les barres de vie."""
    noyau = np.ones((1, 31) if axe else (31, 1), np.uint8)
    n = 0
    for v in vues:
        t, s, w = cv2.split(cv2.cvtColor(v, cv2.COLOR_BGR2HSV))
        m = ((((t >= 44) & (t <= 66)) | (t >= 168) | (t <= 3)) & (s >= 140) & (w >= 165)).astype(np.uint8)
        fin = m - cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((15, 15), np.uint8))   # sans les grandes surfaces
        n += int(cv2.morphologyEx(fin, cv2.MORPH_OPEN, noyau).sum())
    return n


def normaliser(image, cadre):
    """Toutes les mesures du système sont faites sur un jeu de 592 px de haut, centré dans 1280 px."""
    debout, haut, bas, milieu = cadre
    if debout:
        image = redresser(image)
    if image.shape[:2] == (HAUTEUR, LARGEUR):
        return image
    e = HAUTEUR / (bas - haut)
    m = np.float32([[e, 0, LARGEUR / 2 - e * milieu], [0, e, -e * haut]])
    if e < 1:
        image = cv2.GaussianBlur(image, (0, 0), .4 / e)
    return cv2.warpAffine(image, m, (LARGEUR, HAUTEUR), flags=cv2.INTER_CUBIC if e > 1 else cv2.INTER_LINEAR)


def images(chemin, pas=1, voulues=None):
    """Rend (numéro, secondes, image). `voulues` limite aux numéros demandés."""
    video = cv2.VideoCapture(str(chemin))
    if not video.isOpened():
        raise SystemExit(f"Vidéo illisible : {chemin}")
    cadence = video.get(cv2.CAP_PROP_FPS) or 60
    cadre = cadrage(str(chemin))
    fin = max(voulues) if voulues else None
    n = 0
    while fin is None or n <= fin:
        if not video.grab():
            break
        if (n in voulues) if voulues else n % pas == 0:
            bon, image = video.retrieve()
            if bon:
                yield n, n / cadence, normaliser(image, cadre)
        n += 1
    video.release()


def apercus(chemin, debut=None, fin=None, combien=16):
    """Quelques images réparties dans la partie, en sautant de l'une à l'autre sans tout décoder."""
    video, cadre, vues = cv2.VideoCapture(str(chemin)), cadrage(str(chemin)), []
    duree = video.get(cv2.CAP_PROP_FRAME_COUNT) / (video.get(cv2.CAP_PROP_FPS) or 60)
    for t in np.linspace(debut or .08 * duree, min(fin or .95 * duree, duree), combien + 2)[1:-1]:
        video.set(cv2.CAP_PROP_POS_MSEC, 1000 * t)
        bon, image = video.read()
        if bon:
            vues.append(normaliser(image, cadre))
    video.release()
    return vues


def zone_de_jeu(vues):
    """Colonnes utiles : les bandes noires à gauche et à droite sont noires sur toutes les vues."""
    return _bandes_noires(vues, 0)

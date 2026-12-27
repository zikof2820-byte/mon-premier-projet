"""Vidéo -> images redressées, en 1280 px de large. Rien n'est envoyé nulle part."""
import cv2
import numpy as np

LARGEUR = 1280


def redresser(image):
    """Les enregistrements d'iPhone peuvent arriver debout : on remet le jeu à l'horizontale."""
    if image.shape[0] > image.shape[1]:
        image = cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE)
    h, l = image.shape[:2]
    if l != LARGEUR:
        mode = cv2.INTER_AREA if l > LARGEUR else cv2.INTER_CUBIC
        image = cv2.resize(image, (LARGEUR, round(h * LARGEUR / l)), interpolation=mode)
    return image


def images(chemin, pas=1, voulues=None):
    """Rend (numéro, secondes, image). `voulues` limite aux numéros demandés."""
    video = cv2.VideoCapture(str(chemin))
    if not video.isOpened():
        raise SystemExit(f"Vidéo illisible : {chemin}")
    cadence = video.get(cv2.CAP_PROP_FPS) or 60
    fin = max(voulues) if voulues else None
    n = 0
    while fin is None or n <= fin:
        if not video.grab():
            break
        if (n in voulues) if voulues else n % pas == 0:
            bon, image = video.retrieve()
            if bon:
                yield n, n / cadence, redresser(image)
        n += 1
    video.release()


def zone_de_jeu(vues):
    """Colonnes utiles : les bandes noires à gauche et à droite sont noires sur toutes les vues."""
    clair = np.median([v.max(axis=2).mean(axis=0) for v in vues], axis=0) > 25
    x = clair.nonzero()[0]
    return (int(x[0]), int(x[-1]) + 1) if len(x) else (0, vues[0].shape[1])

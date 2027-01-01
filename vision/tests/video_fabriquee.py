"""Écrit une courte vidéo dessinée, avec un joueur, un ennemi et un tir : python video_fabriquee.py sortie.mp4"""
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent))
from test_vision import scene  # noqa: E402


def fabriquer(sortie, images=150):
    alea = np.random.default_rng(1)
    sol = cv2.resize(alea.integers(-12, 12, (148, 320, 3)).astype(np.float32), (1280, 592))
    v = cv2.VideoWriter(str(sortie), cv2.VideoWriter_fourcc(*"mp4v"), 30, (1280, 592))
    for n in range(images):
        vie = 4300 if n < 90 else 3800
        i = scene([(True, 640, 240, vie, vie / 4300, 3), (False, 1000, 300, 5600, .9, 0)])
        cv2.putText(i, "ennemi", (972, 290), 0, .4, (170, 160, 235), 2)
        i = np.clip(i + sol * (i.max(axis=2, keepdims=True) < 90), 0, 255).astype(np.uint8)
        if 74 <= n < 90:                    # le projectile part de l'ennemi et arrive sur moi quand la vie baisse
            x, y = int(940 - (n - 74) * 14), int(345 - (n - 74) * 3)
            cv2.circle(i, (x, y), 13, (140, 90, 250), -1)
            cv2.circle(i, (x, y), 7, (255, 255, 255), -1)
        i[:, :60] = i[:, -60:] = 0
        v.write(i)
    v.release()


if __name__ == "__main__":
    fabriquer(sys.argv[1])

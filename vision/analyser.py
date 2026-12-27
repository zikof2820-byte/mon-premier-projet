"""Analyse complète d'une vidéo : python3 analyser.py ma-video.mp4 --debut 8 --fin 54

Écrit `sorties/<nom>/analyse.json`, sans aucun pseudo.
"""
import argparse
import json
import multiprocessing
import os
import time
from pathlib import Path

import cv2

import interface
import tirs
from detecter import detecter
from extraire import images, zone_de_jeu
from suivre import Suivi, combler, lisser_cubes, lisser_vie


_zone = None


def _preparer(zone):
    """Un processus par coeur, chacun avec un lecteur à un seul fil : ils ne se gênent pas."""
    global _zone
    _zone = zone
    cv2.setNumThreads(1)
    import onnxruntime as ort
    ouvrir = ort.InferenceSession

    def ouvrir_seul(modele, sess_options=None, **reste):
        sess_options = sess_options or ort.SessionOptions()
        sess_options.intra_op_num_threads = 1
        return ouvrir(modele, sess_options=sess_options, **reste)
    ort.InferenceSession = ouvrir_seul


def _une_image(image):
    return detecter(image, _zone), interface.super_pret(image)


def par_lots(suite, taille):
    lot = []
    for x in suite:
        lot.append(x)
        if len(lot) == taille:
            yield lot
            lot = []
    if lot:
        yield lot


def suivre_video(chemin, debut=None, fin=None, pas=2):
    video = cv2.VideoCapture(str(chemin))
    cadence = video.get(cv2.CAP_PROP_FPS) or 60
    video.release()
    vues = [i for _, t, i in images(chemin, pas=20) if t < (debut or 8)]
    table = interface.joueurs(vues)
    utiles = lambda pas: ((n, t, i) for n, t, i in images(chemin, pas) if t >= (debut or 0) and t <= (fin or 1e9))
    zone = zone_de_jeu([i for _, _, i in utiles(180)])
    suivi, etat, compteur, t0 = Suivi(zone, cadence / pas), {}, None, time.time()
    with multiprocessing.get_context("spawn").Pool(os.cpu_count(), _preparer, (zone,)) as equipe:
        for lot in par_lots(utiles(pas), 48):
            for (n, t, image), (trouves, pret) in zip(lot, equipe.map(_une_image, [i for _, _, i in lot], chunksize=3)):
                suivi.image(image, trouves)
                if suivi.n % 6 == 1:
                    compteur = interface.restants(image, zone[0]) or compteur
                etat[suivi.n] = dict(image=n, t=round(t, 3), restants=compteur, super=pret,
                                     camera=[round(float(v), 3) for v in suivi.camera.pos], points=suivi.camera.points)
    return dict(table=table, pistes=suivi.pistes_sures(), etat=etat, zone=zone, cadence=cadence, pas=pas,
                duree=time.time() - t0)


def resumer(brut):
    """Mesures lissées, sans aucun pseudo."""
    table, etat = brut["table"], brut["etat"]
    unites = []
    for p in brut["pistes"]:
        p.vus = combler(p.vus)
        vie, cubes = lisser_vie(p.vus), lisser_cubes(p.vus)
        if p.type == "moi":
            brawler, note = next((b for _, b, moi in table if moi), None), 1.0
        elif p.type == "ennemi":
            brawler, note = interface.brawler_de(p.noms, table)
        else:
            brawler, note = None, 0
        unites.append(dict(id=p.id, type=p.type, brawler=brawler, note_brawler=round(note, 2), vus=[
            dict(image=etat[k]["image"], x=round(float(m["pos"][0]), 3), y=round(float(m["pos"][1]), 3),
                 barre=[round(float(v), 1) for v in m["barre"]], pieds=[round(float(v), 1) for v in m["pieds"]],
                 vie=vie[k], lue=m["vie"], part=None if m["part"] is None else round(m["part"], 2),
                 cubes=cubes[k], munitions=m.get("munitions"), mode=m["mode"]) for k, m in sorted(p.vus.items())]))
    return dict(cadence=brut["cadence"], pas=brut["pas"], zone=brut["zone"], secondes_de_calcul=round(brut["duree"], 1),
                images=len(etat), brawlers=sorted(b for _, b, _ in table), etat=list(etat.values()), unites=unites)


def analyser(chemin, debut=None, fin=None, pas=2):
    r = resumer(suivre_video(chemin, debut, fin, pas))
    t0 = time.time()
    r["tirs"], r["attaques"] = tirs.trouver(chemin, r), tirs.attaques_du_joueur(r)
    r["secondes_de_calcul"] = round(r["secondes_de_calcul"] + time.time() - t0, 1)
    return r


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("video"); a.add_argument("--debut", type=float); a.add_argument("--fin", type=float)
    a.add_argument("--pas", type=int, default=2); a.add_argument("--nom", default="partie-1")
    o = a.parse_args()
    dossier = Path(__file__).parent / "sorties" / o.nom
    dossier.mkdir(parents=True, exist_ok=True)
    r = analyser(o.video, o.debut, o.fin, o.pas)
    (dossier / "analyse.json").write_text(json.dumps(r, ensure_ascii=False))
    print(f"{r['images']} images en {r['secondes_de_calcul']} s, {len(r['unites'])} unités, {len(r['tirs'])} tirs en vol, {len(r['attaques'])} attaques du joueur -> {dossier / 'analyse.json'}")

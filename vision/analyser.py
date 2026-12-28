"""Analyse complète d'une vidéo : python3 analyser.py ma-video.mp4 --debut 8 --fin 54

Écrit `sorties/<nom>/analyse.json`, sans aucun pseudo.
"""
import argparse
import json
import multiprocessing
import time
from pathlib import Path

import cv2

import interface
import machine
import terrain
import tirs
from detecter import detecter
from extraire import apercus, images, zone_de_jeu
from suivre import Camera, Suivi, combler, lisser_cubes, lisser_vie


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


def _lire_lot(lot):
    """Pour chaque image du lot sauf la première, qui ne sert que d'image d'avant."""
    camera = Camera(_zone)
    gris = [None if i is None else cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for _, _, i in lot]
    return [(detecter(i, _zone), interface.super_pret(i), (None, 0) if avant is None else camera.deplacement(avant, g))
            for avant, g, (_, _, i) in zip(gris, gris[1:], lot[1:])]


def par_lots(suite, taille):
    """Lots d'images qui se suivent, chacun précédé de la dernière image du lot d'avant."""
    lot = [(None, None, None)]
    for x in suite:
        lot.append(x)
        if len(lot) > taille:
            yield lot
            lot = [x]
    if len(lot) > 1:
        yield lot


def debut_de_partie(chemin, cadence, zone, cherche=60):
    """Seconde où « Brawlers restants » apparaît : avant, c'est l'écran de chargement. 0 si on ne le voit pas."""
    for _, t, image in images(chemin, voulues=set(range(0, round(cherche * cadence), max(1, round(cadence / 3))))):
        if (interface.restants(image, zone[0]) or 0) >= 2:
            return t
    return 0


def suivre_video(chemin, debut=None, fin=None, pas=None):
    t0 = time.time()
    video = cv2.VideoCapture(str(chemin))
    cadence = video.get(cv2.CAP_PROP_FPS) or 60
    video.release()
    pas = pas or max(1, round(cadence / 30))     # 30 images par seconde suffisent
    zone = zone_de_jeu(apercus(chemin, debut, fin))
    debut = debut_de_partie(chemin, cadence, zone) if debut is None else debut
    # l'écran de chargement, au tout début, dit quel joueur a quel Brawler
    vues = [i for _, _, i in images(chemin, voulues=set(range(0, round((debut or 8) * cadence), 20)))]
    table = interface.joueurs(vues)
    utiles = lambda pas: ((n, t, i) for n, t, i in images(chemin, pas) if t >= (debut or 0) and t <= (fin or 1e9))
    suivi, etat, compteur = Suivi(zone, cadence / pas), {}, None
    n_equipe = machine.equipiers()
    with multiprocessing.get_context("spawn").Pool(n_equipe, _preparer, (zone,)) as equipe:
        for lot, reponses in tirs.en_avance(equipe, _lire_lot, par_lots(utiles(pas), 12), n_equipe + 1):
            for (n, t, image), (trouves, pret, mesure) in zip(lot[1:], reponses):
                suivi.image(image, trouves, mesure)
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


def analyser(chemin, debut=None, fin=None, pas=None):
    t0 = time.time()
    r = resumer(suivre_video(chemin, debut, fin, pas))
    r["tirs"], r["attaques"] = tirs.trouver(chemin, r), tirs.attaques_du_joueur(r)
    r["coups"] = tirs.coups_recus(r, r["tirs"])
    r["terrain"] = terrain.lire(chemin, r)
    r["secondes_de_calcul"] = round(time.time() - t0, 1)
    return r


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("video"); a.add_argument("--debut", type=float); a.add_argument("--fin", type=float)
    a.add_argument("--pas", type=int); a.add_argument("--nom", default="partie-1")
    o = a.parse_args()
    dossier = Path(__file__).parent / "sorties" / o.nom
    dossier.mkdir(parents=True, exist_ok=True)
    r = analyser(o.video, o.debut, o.fin, o.pas)
    (dossier / "analyse.json").write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    print(f"{r['images']} images en {r['secondes_de_calcul']} s, {len(r['unites'])} unités, {len(r['tirs'])} tirs en vol, {len(r['attaques'])} attaques du joueur -> {dossier / 'analyse.json'}")

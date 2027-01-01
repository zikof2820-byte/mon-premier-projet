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
import score
import terrain
import tirs
from detecter import detecter
from extraire import apercus, images, zone_de_jeu
from suivre import Camera, Suivi, combler, lisser_cubes, lisser_vie


_zone = _equipe = _forme = None


def _preparer(zone, equipe, forme):
    """Un processus par coeur, chacun avec un lecteur à un seul fil : ils ne se gênent pas."""
    global _zone, _equipe, _forme
    _zone, _equipe, _forme = zone, equipe, forme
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
    out = []
    for avant, g, (_, _, i) in zip(gris, gris[1:], lot[1:]):
        elimine = _equipe == "manches" and interface.spectateur(i)      # ailleurs, on revient en jeu
        out.append((detecter(i, _zone, equipe=bool(_equipe), joueur=not elimine), None if elimine else interface.super_pret(i),
                    (None, 0) if avant is None else camera.deplacement(avant, g), interface.equipes(i) if _equipe == "manches" else None, elimine,
                    score.lire_score(i, _zone, _forme)))
    return out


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


def bornes_equipe(chemin, cadence, en_jeu):
    """Début et fin de la partie : tant que le bandeau des deux équipes est affiché."""
    total = int(cv2.VideoCapture(str(chemin)).get(cv2.CAP_PROP_FRAME_COUNT))
    return bornes([(t, en_jeu(i)) for _, t, i in images(chemin, voulues=set(range(0, total, round(cadence / 2))))])


def bornes(vus):
    """`vus` : (seconde, côtés affichés). De la première à la dernière image où les deux côtés sont là,
    puis tant qu'il en reste au moins un, à deux secondes près : le bandeau clignote pendant un compte à rebours."""
    surs = [k for k, (_, n) in enumerate(vus) if n == 2]
    if not surs:
        return 0, None
    fin = surs[-1]
    for k in range(fin + 1, len(vus)):
        if vus[k][1] and vus[k][0] - vus[fin][0] <= 2.5:
            fin = k
    return vus[surs[0]][0], vus[fin][0]


def suivre_video(chemin, debut=None, fin=None, pas=None):
    t0 = time.time()
    video = cv2.VideoCapture(str(chemin))
    cadence = video.get(cv2.CAP_PROP_FPS) or 60
    video.release()
    pas = pas or max(1, round(cadence / 30))     # 30 images par seconde suffisent
    vues = apercus(chemin, debut, fin)
    zone = zone_de_jeu(vues)
    portraits = sum(interface.equipes(v) is not None for v in vues) >= 4      # modes où l'on ne revient pas en jeu
    bandeau = None if portraits else interface.bandeau_fixe(vues, zone)
    equipe = "manches" if portraits else "score" if bandeau else ""
    if equipe and (debut is None or fin is None):
        a, b = bornes_equipe(chemin, cadence, (lambda i: 2 if interface.equipes(i) else 0) if portraits else lambda i: interface.bandeau_visible(i, bandeau))
        debut, fin = a if debut is None else debut, b if fin is None else fin
    elif debut is None:
        debut = debut_de_partie(chemin, cadence, zone)
    forme = score.presentation(apercus(chemin, debut, fin), zone) if bandeau else None
    # l'écran de chargement, au tout début, dit quel joueur a quel Brawler
    vues = [] if equipe else [i for _, _, i in images(chemin, voulues=set(range(0, round((debut or 8) * cadence), 20)))]
    table = [] if equipe else interface.joueurs(vues)      # en 3 contre 3, cet écran ne nomme pas les Brawlers
    utiles = lambda pas: ((n, t, i) for n, t, i in images(chemin, pas) if t >= (debut or 0) and t <= (fin or 1e9))
    suivi, etat, compteur = Suivi(zone, cadence / pas, bool(equipe)), {}, None
    n_equipe = machine.equipiers()
    with multiprocessing.get_context("spawn").Pool(n_equipe, _preparer, (zone, equipe, forme)) as lecteurs:
        for lot, reponses in tirs.en_avance(lecteurs, _lire_lot, par_lots(utiles(pas), 12), n_equipe + 1):
            for (n, t, image), (trouves, pret, mesure, camps, elimine, lu) in zip(lot[1:], reponses):
                suivi.image(image, trouves, mesure)
                if suivi.n % 6 == 1 and not equipe:
                    compteur = interface.restants(image, zone[0]) or compteur
                etat[suivi.n] = dict(image=n, t=round(t, 3), restants=compteur, super=pret,
                                     camera=[round(float(v), 3) for v in suivi.camera.pos], points=suivi.camera.points)
                if portraits:
                    etat[suivi.n] |= dict(equipes=camps, elimine=bool(elimine))
                if forme:
                    etat[suivi.n]["score"] = lu
    return dict(mode="3 contre 3" if equipe else "survivant", table=table, pistes=suivi.pistes_sures(), etat=etat, zone=zone, cadence=cadence, pas=pas, score=forme and forme["sorte"],
                duree=time.time() - t0)


def est_un_coffre(vies):
    """Un coffre-fort a bien plus de points de vie que n'importe quel Brawler."""
    lues = [v for v in vies if v]
    return len(lues) >= 5 and sum(v >= 15000 for v in lues) >= .8 * len(lues)


def resumer(brut):
    """Mesures lissées, sans aucun pseudo."""
    table, etat = brut["table"], brut["etat"]
    unites = []
    for p in brut["pistes"]:
        p.vus = combler(p.vus)
        vie, cubes = lisser_vie(p.vus), lisser_cubes(p.vus)
        if brut["mode"] == "3 contre 3":
            cubes = dict.fromkeys(cubes)        # pas de cubes de puissance dans ce mode
        genre = p.type
        if brut.get("score") == "pourcent" and genre != "moi" and est_un_coffre([m["vie"] for m in p.vus.values()]):
            genre = "caisse"                    # il ne bouge pas et ne tire pas : un objet, pas un joueur
        if p.type == "moi":
            brawler, note = next((b for _, b, moi in table if moi), None), 1.0
        elif p.type == "ennemi":
            brawler, note = interface.brawler_de(p.noms, table)
        else:
            brawler, note = None, 0
        unites.append(dict(id=p.id, type=genre, coffre=genre != p.type, brawler=brawler, note_brawler=round(note, 2), vus=[
            dict(image=etat[k]["image"], x=round(float(m["pos"][0]), 3), y=round(float(m["pos"][1]), 3),
                 barre=[round(float(v), 1) for v in m["barre"]], pieds=[round(float(v), 1) for v in m["pieds"]],
                 vie=vie[k], lue=m["vie"], part=None if m["part"] is None else round(m["part"], 2),
                 cubes=cubes[k], munitions=m.get("munitions"), mode=m["mode"]) for k, m in sorted(p.vus.items())]))
    # d'une manche à l'autre, je disparais puis je reviens : c'est toujours moi
    miens = sorted((u for u in unites if u["type"] == "moi"), key=lambda u: u["vus"][0]["image"])
    if brut["mode"] == "3 contre 3" and len(miens) > 1:
        for u in miens[1:]:
            fin = miens[0]["vus"][-1]["image"]
            miens[0]["vus"] += [m for m in u["vus"] if m["image"] > fin]
            unites.remove(u)
    return dict(mode=brut["mode"], score=brut.get("score"), cadence=brut["cadence"], pas=brut["pas"], zone=brut["zone"], secondes_de_calcul=round(brut["duree"], 1),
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

"""Analyse une partie et écrit un bilan en français : python partie.py ma-video.mp4 [--video]

Sous Windows, glisser la vidéo sur « analyser-ma-partie.bat » fait la même chose.
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

import machine
from terrain import case_de, scene_de, terrain_en

ICI = Path(__file__).parent


def minute(secondes):
    return f"{int(secondes) // 60}:{int(secondes) % 60:02d}"


def bilan(analyse):
    """Ce que le système a vu, sans rien affirmer de ce qu'il ne lit pas."""
    temps = {e["image"]: e["t"] for e in analyse["etat"]}
    moi = next((u for u in analyse["unites"] if u["type"] == "moi"), None)
    if moi is None:
        return ("Je n'ai pas trouvé ton personnage. La barre de vie doit être verte (réglage normal du jeu), "
                "et la vidéo doit montrer l'écran entier.")
    dernier = lambda champ: next((m[champ] for m in reversed(moi["vus"]) if m.get(champ) is not None), None)
    restants = [e["restants"] for e in analyse["etat"] if e["restants"]]
    ennemis = [u for u in analyse["unites"] if u["type"] == "ennemi" and len(u["vus"]) >= analyse["cadence"] / analyse["pas"] / 2]
    lignes = [f"Ton Brawler : {moi['brawler'] or 'inconnu (écran de chargement absent de la vidéo)'}",
              f"Tu es suivi de {minute(temps[moi['vus'][0]['image']])} à {minute(temps[moi['vus'][-1]['image']])}, avec {dernier('cubes') or 0} cube(s) à la fin"]
    if restants:
        lignes.append(f"Brawlers restants : {restants[0]} au début, {restants[-1]} à la fin")
    lignes.append(f"Ennemis vus plus d'une demi-seconde : {len(ennemis)}"
                  + "".join(f"\n  - {minute(temps[u['vus'][0]['image']])} : {u['brawler'] or 'Brawler inconnu'}" for u in ennemis))
    tirs, supers = (sum(a["sorte"] == s for a in analyse["attaques"]) for s in ("tir", "super"))
    lignes.append(f"Tes attaques : {tirs} tirs et {supers} Super")
    coups = analyse["coups"]
    lignes.append(f"Coups reçus : {len(coups)}, soit {sum(c['perte'] for c in coups)} points de vie"
                  + "".join(f"\n  - {minute(temps[c['image']])} : -{c['perte']}" + (" (tir vu arriver)" if c["tir"] is not None else "") for c in coups))
    lignes += decor(analyse, moi)
    return "\n".join(lignes)


def decor(analyse, moi):
    """Le terrain lu, et le temps passé dans les buissons."""
    scenes = analyse.get("terrain") or []
    carte = max(scenes, key=lambda s: s["fin"] - s["debut"], default=dict(lignes=[]))    # pas l'écran de fin
    compte = {c: sum(l.count(c) for l in carte["lignes"]) for c in ".#~b"}
    if not sum(compte.values()):
        return ["Terrain : pas lu"]
    ou = [terrain_en(s, *case_de(s, m["x"], m["y"], m["image"]))
          for m in moi["vus"] for s in [scene_de(scenes, m["image"])] if s]
    lues = [c for c in ou if c != "?"]
    return [f"Terrain lu : {sum(compte.values())} cases, dont {compte['#']} de mur, {compte['~']} d'eau et {compte['b']} de buisson"
            + (f"\nTemps passé dans un buisson : environ {100 * lues.count('b') / len(lues):.0f} %" if lues else "")]


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a = argparse.ArgumentParser()
    a.add_argument("video"); a.add_argument("--debut", type=float); a.add_argument("--fin", type=float)
    a.add_argument("--nom"); a.add_argument("--video", dest="annotee", action="store_true", help="fait aussi la vidéo annotée")
    a.add_argument("--lecteurs", type=int, help="nombre de lecteurs en même temps ; choisi selon la mémoire libre sinon")
    o = a.parse_args()
    machine.limite = o.lecteurs
    if not Path(o.video).is_file():
        raise SystemExit(f"Vidéo introuvable : {o.video}")
    from analyser import analyser
    libre = machine.memoire_libre()
    print(f"Mémoire libre : {libre} Mo, {machine.equipiers()} lecteur(s) en même temps.", flush=True)
    if libre is not None and libre < 1200:
        print("C'est peu : ferme le navigateur et les autres applications pour aller plus vite.", flush=True)
    dossier = ICI / "sorties" / (o.nom or re.sub(r"[^\w-]+", "-", Path(o.video).stem) or "partie")
    dossier.mkdir(parents=True, exist_ok=True)
    print("Analyse en cours. Tu peux laisser tourner, rien n'est envoyé sur Internet.", flush=True)
    t0 = time.time()
    r = analyser(o.video, o.debut, o.fin)
    (dossier / "analyse.json").write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    texte = bilan(r)
    (dossier / "bilan.txt").write_text(texte, encoding="utf-8")
    print(f"\n{texte}\n\nCalcul : {minute(time.time() - t0)} pour {r['images']} images ({r['images'] / (time.time() - t0):.1f} par seconde).")
    if o.annotee:
        from rapport import rapport
        rapport(o.video, r, dossier / "rapport.mp4")
    print(f"Résultats : {dossier}")

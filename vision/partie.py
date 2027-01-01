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
import cartes
import score
from terrain import case_de, scene_de, terrain_en

ICI = Path(__file__).parent


def minute(secondes):
    return f"{int(secondes) // 60}:{int(secondes) % 60:02d}"


def deroule(analyse, tenue=.7):
    """3 contre 3 : éliminations et manches. Un changement ne compte que s'il tient `tenue` seconde (les portraits clignotent)."""
    etats = [e for e in analyse["etat"] if e.get("equipes")]
    out, sur, essai, depuis = [], None, None, 0
    for e in etats:
        lu = [e["equipes"]["nous"], e["equipes"]["eux"], e["equipes"]["manches"]]
        if lu != essai:
            essai, depuis = lu, e["t"]
        if e["t"] - depuis < tenue or lu == sur:
            continue
        if sur is not None:
            for k, camp in enumerate(("nous", "eux")):
                out += [dict(t=depuis, quoi="elimine", camp=camp, qui=i) for i in range(3) if sur[k][i] and not lu[k][i]]
            out += [dict(t=depuis, quoi="manche", camp=lu[2][i], qui=i) for i in range(3) if lu[2][i] and not sur[2][i]]
        sur = lu
    return out


def conseils(nom):
    """Le plan de jeu du Brawler reconnu, s'il a déjà été écrit."""
    dossier = str(ICI.parent / "savoir")
    if dossier not in sys.path:
        sys.path.append(dossier)
    try:
        import fiches
        b = fiches.trouver(nom) if nom else None
        plan = fiches.tout()[1].get(b["nom"]) if b else None
    except (ImportError, OSError):          # le dossier vision copié seul
        return []
    if plan is None:
        return [f"Conseils pour {b['nom']} : son plan de jeu n'est pas encore écrit"] if b else []
    return [f"Conseils pour {b['nom']} (écrits à la main, pas tirés de cette partie) :\n  - Placement : {plan['placement']}\n  - Super : {plan['super']}\n  - À éviter : {plan['eviter']}"]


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
    anonymes = sum(not u["brawler"] for u in ennemis)
    equipe = analyse.get("mode") == "3 contre 3"
    lignes = [f"Ton Brawler : {moi['brawler'] or 'inconnu (écran de chargement absent de la vidéo)'}",
              f"Tu es suivi de {minute(temps[moi['vus'][0]['image']])} à {minute(temps[moi['vus'][-1]['image']])}"
              + ("" if equipe else f", avec {dernier('cubes') or 0} cube(s) à la fin")]
    if restants:
        lignes.append(f"Brawlers restants : {restants[0]} au début, {restants[-1]} à la fin")
    lignes.append(f"Ennemis vus plus d'une demi-seconde : {len(ennemis)}" + (" (un même ennemi compte à chaque apparition)" if equipe else "")
                  + "".join(f"\n  - {minute(temps[u['vus'][0]['image']])} : {u['brawler']}" for u in ennemis if u["brawler"])
                  + (f"\n  - {anonymes} sans Brawler reconnu" if anonymes else ""))
    if equipe and not any(e.get("equipes") for e in analyse["etat"]):
        lignes.insert(1, score.raconter(analyse, minute))
    elif equipe:
        faits = deroule(analyse)
        compte = lambda quoi, camp: sum(f["quoi"] == quoi and f["camp"] == camp for f in faits)
        lignes.insert(1, f"Mode 3 contre 3 : manches {compte('manche', 'nous')} pour vous, {compte('manche', 'eux')} pour eux ; "
                         f"éliminations {compte('elimine', 'eux')} pour vous, {compte('elimine', 'nous')} pour eux"
                      + "".join(f"\n  - {minute(f['t'])} : " + (f"manche {f['qui'] + 1} " + ("gagnée" if f["camp"] == "nous" else "perdue") if f["quoi"] == "manche"
                                else ("un des vôtres" if f["camp"] == "nous" else "un ennemi") + " éliminé") for f in faits))
    tirs, supers = (sum(a["sorte"] == s for a in analyse["attaques"]) for s in ("tir", "super"))
    lignes.append(f"Tes attaques : {tirs} tirs et {supers} Super")
    coups = analyse["coups"]
    lignes.append(f"Coups reçus : {len(coups)}, soit {sum(c['perte'] for c in coups)} points de vie"
                  + "".join(f"\n  - {minute(temps[c['image']])} : -{c['perte']}" + (" (tir vu arriver)" if c["tir"] is not None else "") for c in coups))
    lignes += decor(analyse, moi) + conseils(moi["brawler"])
    return "\n".join(lignes)


def decor(analyse, moi):
    """Le terrain lu, et le temps passé dans les buissons."""
    scenes = analyse.get("terrain") or []
    carte = max(scenes, key=lambda s: s["fin"] - s["debut"], default=dict(lignes=[]))    # pas l'écran de fin
    compte = {c: sum(l.count(c) for l in carte["lignes"]) for c in ".#~b"}
    if not sum(compte.values()):
        return ["Terrain : pas lu"]
    plan = carte.get("carte")
    detail = {c: sum(l.count(c) for l in carte.get("detail", ())) for c in "Xrs"}
    if plan:
        lu = (f"Carte reconnue : {cartes.nom_de(plan['images'])}, plan n° {plan['images'][0]} du catalogue, {len(carte['lignes'][0])} x {len(carte['lignes'])} cases "
              f"(ressemblance {plan['points']:.0f} points, {plan['autre']:.0f} pour la carte différente la plus proche)"
              + (f"\n  - des variantes presque pareilles existent, n° {', '.join(map(str, plan['variantes']))}" if plan["variantes"] else "")
              + f"\n  - {compte['#']} cases de mur ou d'obstacle, dont {detail['X']} blocs marqués indestructibles, {compte['~']} d'eau et {compte['b']} de buisson"
              + "\n  - un mur cassé pendant la partie reste noté comme un mur")
    else:
        lu = (f"Carte inconnue du catalogue ou trop peu vue : terrain lu case par case, {sum(compte.values())} cases, "
              f"dont {compte['#']} de mur, {compte['~']} d'eau et {compte['b']} de buisson")
    ou = [terrain_en(s, *case_de(s, m["x"], m["y"], m["image"]))
          for m in moi["vus"] for s in [scene_de(scenes, m["image"])] if s]
    lues = [c for c in ou if c != "?"]
    return [lu + (f"\nTemps passé dans un buisson : environ {100 * lues.count('b') / len(lues):.0f} %" if lues else "")]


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
    duree = time.time() - t0
    texte += f"\n\nCalcul : {minute(duree)} pour {r['images']} images ({r['images'] / duree:.1f} par seconde), mémoire libre au départ {libre} Mo."
    (dossier / "bilan.txt").write_text(texte + "\n", encoding="utf-8")
    print(f"\n{texte}")
    if o.annotee:
        from rapport import rapport
        rapport(o.video, r, dossier / "rapport.mp4")
    print(f"Résultats : {dossier}")

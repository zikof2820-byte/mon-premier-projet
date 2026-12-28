"""Contrôle qualité : mesures automatiques + avis noté après visionnage. Les deux sont obligatoires."""
import re
from . import etat, histoire
from .commun import ErreurStudio, config, donnees, executer, journal, maintenant, sonder, sonie
from .publication import legende

AVIS = ("histoire", "accroche", "coherence_scenes", "personnages_constants", "animations", "fluidite", "voix_comprehensibles")


def mesurer(ident):
    e, c, s = etat.rafraichir(etat.charger(ident)), config(), histoire.scenario(ident)
    if not e["etapes"]["montage"]:
        raise ErreurStudio("Pas de montage à contrôler")
    f, m, v = donnees() / e["final"], e["montage"], c["video"]
    i, (lufs, crete) = sonder(f), sonie(f)
    r = executer(["ffmpeg", "-hide_banner", "-nostats", "-i", f, "-vf", "blackdetect=d=0.7:pix_th=0.08,freezedetect=n=-55dB:d=2.5",
                  "-af", "silencedetect=n=-45dB:d=3", "-f", "null", "-"]).stderr
    mus = m["musique"]
    t = {"format 9:16": (i["largeur"], i["hauteur"]) == (v["largeur"], v["hauteur"]),
         "encodage compatible": i["codec"] == "h264" and i["pixels"] == "yuv420p",
         "durée conforme": abs(i["duree"] - m["duree_prevue"]) < 0.15
         and c["histoire"]["duree_min_s"] <= i["duree"] <= c["histoire"]["duree_max_s"],
         "son présent": i["audio"] and lufs is not None,
         "niveau sonore": lufs is not None and c["audio"]["sonie_min"] <= lufs <= c["audio"]["sonie_max"],
         "pas de saturation": crete is not None and crete <= -0.5,
         "pas d'écran noir": "black_start" not in r,
         "pas d'image figée": "freeze_start" not in r,
         "pas de silence de 3 s": "silence_start" not in r,
         "musique présente": bool(mus) or bool(s.get("sans_musique"))}
    if mus:
        t["musique depuis 00:00"] = mus["debut"] == 0
        t["volume musical"] = mus["volume"] == c["musique"][f"volume_{mus['intensite']}"]
        vx, mx = m.get("voix_lufs"), m.get("musique_lufs")
        t["voix au-dessus de la musique"] = vx is not None and (mx is None or vx - mx >= c["musique"]["ecart_min_voix_lu"])
    try:
        legende(s.get("description", ""), s.get("hashtags", []))
        t["description et 5 hashtags"] = True
    except ErreurStudio:
        t["description et 5 hashtags"] = False
    return {"tests": t, "mesures": {"duree": round(i["duree"], 2), "lufs": lufs, "crete": crete,
                                  "voix_lufs": m.get("voix_lufs"), "musique_lufs": m.get("musique_lufs")}}


def controler(ident, avis=None):
    """avis : {critère: {"note": 0-10, "constat": "ce qui a été vu"}}"""
    r, mini = mesurer(ident), config()["controle"]["note_minimale"]
    pb = [k for k, ok in r["tests"].items() if not ok]
    if not avis:
        pb.append("visionnage non fait")
    else:
        for k in AVIS:
            a = avis.get(k) or {}
            if not isinstance(a.get("note"), (int, float)) or len(a.get("constat", "").strip()) < 10:
                pb.append(f"{k} : non examiné")
            elif a["note"] < mini:
                pb.append(f"{k} : {a['note']}/10 — {a['constat']}")
    r.update(avis=avis, problemes=pb, valide=not pb, date=maintenant().isoformat(timespec="seconds"))
    e = etat.charger(ident)
    e["controle"], e["etapes"]["controle"] = r, not pb
    etat.sauver(e)
    journal("controle", "validé" if not pb else "refusé : " + " ; ".join(pb), ident)
    return r

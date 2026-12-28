"""MODULES 3 et 4 — Images et animations : dépôt contrôlé, file d'attente, quotas Gemini."""
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from . import etat, histoire
from .commun import (ErreurStudio, config, dossier, donnees, ecrire, fuseau, journal, lire, maintenant, sonder)


def _ranger(ident, scene, source, genre):
    e = etat.charger(ident)
    if str(scene) not in e["scenes"]:
        raise ErreurStudio(f"{ident} n'a pas de scène {scene}")
    source = Path(source)
    info = sonder(source)
    if not info["largeur"]:
        raise ErreurStudio(f"{source.name} ne contient pas d'image")
    ratio = info["largeur"] / info["hauteur"]
    if abs(ratio - 9 / 16) > (0.12 if genre == "image" else 0.02):
        raise ErreurStudio(f"{info['largeur']}x{info['hauteur']} n'est pas vertical 9:16")
    if info["largeur"] < 700:
        raise ErreurStudio(f"Définition trop faible : {info['largeur']}x{info['hauteur']}")
    if genre == "clip":
        prevu = histoire.scenario(ident)["scenes"][int(scene) - 1].get("duree", 10)
        if not info["audio"]:
            raise ErreurStudio("Clip sans piste son : les voix manquent")
        if info["duree"] < prevu - 1:
            raise ErreurStudio(f"Clip trop court : {info['duree']:.1f} s au lieu de {prevu} s")
    d = dossier("images" if genre == "image" else "animations", ident)
    n = 1 + len(list(d.glob(f"scene-{int(scene):02d}-v*")))  # on garde toutes les versions
    cible = d / f"scene-{int(scene):02d}-v{n}{source.suffix.lower()}"
    shutil.copy2(source, cible)
    e["scenes"][str(scene)][genre] = cible.relative_to(donnees()).as_posix()
    etat.invalider_apres(e, "images" if genre == "image" else "animations")
    etat.sauver(etat.rafraichir(e))
    journal(genre, f"scène {scene} enregistrée ({cible.name})", ident)
    return cible


def deposer_image(ident, scene, source):
    return _ranger(ident, scene, source, "image")


def deposer_clip(ident, scene, source):
    r = _ranger(ident, scene, source, "clip")
    q = quota()
    q["temporaires"] = 0
    q.setdefault("generations", []).append(maintenant().isoformat(timespec="seconds"))
    q["generations"] = q["generations"][-500:]
    ecrire(_fq(), q)
    return r


def _fq():
    return dossier("etat") / "quota.json"


def quota():
    return lire(_fq()) or {"bloque_jusqu": None, "motif": None, "temporaires": 0, "generations": []}


HUMAIN = ("connexion", "mot de passe", "captcha", "sign in", "login", "robot", "abonnement requis", "paiement")
LIMITE = ("limite", "limit", "quota", "réinitialis", "reset", "429", "resource_exhausted")
PASSAGER = ("réessay", "try again", "timeout", "réseau", "network", "500", "502", "503", "hors ligne", "offline")
REFUS = ("politique", "policy", "règles", "guidelines", "refus", "can't generate", "ne peux pas")


def classer(message):
    m = message.lower()
    for nom, cles in (("humain", HUMAIN), ("quota", LIMITE), ("contenu", REFUS), ("temporaire", PASSAGER)):
        if any(k in m for k in cles):
            return nom
    return "inconnu"


def heure_de_reprise(texte, ref=None):
    """« 14:46 » (heure de Paris, prochaine occurrence) ou date ISO avec fuseau."""
    ref = ref or maintenant()
    if len(texte) <= 5:
        h, m = map(int, texte.replace("h", ":").split(":"))
        l = ref.astimezone(fuseau())
        t = l.replace(hour=h, minute=m, second=0, microsecond=0)
        return t if t > l else t + timedelta(days=1)
    t = datetime.fromisoformat(texte)
    if t.tzinfo is None:
        t = t.replace(tzinfo=fuseau())
    if t <= ref:
        raise ErreurStudio("L'heure de reprise est déjà passée")
    return t


def signaler_echec(ident, scene, message, reprise=None):
    """Enregistre l'échec et dit quoi faire. N'autorise jamais une boucle de tentatives."""
    c, genre = config()["quotas"], classer(message)
    e, q = etat.charger(ident), quota()
    s = e["scenes"].get(str(scene))
    if s is None:
        raise ErreurStudio(f"{ident} n'a pas de scène {scene}")
    if reprise and genre != "humain":
        genre = "quota"
    jusqu, now = None, maintenant()
    if genre == "quota":
        jusqu = (heure_de_reprise(reprise) if reprise else now + timedelta(hours=c["fenetre_h"])) \
            + timedelta(minutes=c["marge_min"])
        action = "attendre puis reprendre"
    elif genre == "temporaire":
        att = c["attentes_temporaires_min"]
        n = q.get("temporaires", 0)
        q["temporaires"] = n + 1
        if n >= len(att):
            genre, action = "humain", "la panne dure : prévenir Flow"
        else:
            jusqu, action = now + timedelta(minutes=att[n]), f"réessayer dans {att[n]} min"
    elif genre == "humain":
        action = "prévenir Flow, rien ne peut avancer sans lui"
    else:
        s["essais"] += 1
        action = "reformuler le prompt plus simplement puis réessayer une fois" \
            if s["essais"] < c["essais_max_par_scene"] else "trop d'essais : réécrire la scène ou prévenir Flow"
    s["echecs"].append({"date": now.isoformat(timespec="seconds"), "genre": genre, "message": message[:300]})
    if jusqu:
        q.update(bloque_jusqu=jusqu.isoformat(timespec="seconds"), motif=genre)
    if genre == "humain":
        q.update(bloque_jusqu=None, motif="humain")
    etat.sauver(e)
    ecrire(_fq(), q)
    journal("animation", f"scène {scene} : {genre} — {message[:200]}", ident)
    return {"genre": genre, "action": action, "reprise": jusqu and jusqu.astimezone(fuseau()).isoformat(timespec="minutes")}


def debloquer():
    q = quota()
    q.update(bloque_jusqu=None, motif=None, temporaires=0)
    ecrire(_fq(), q)


def prochaine_action(ident=None):
    """La seule question à poser au réveil : que faire maintenant ?"""
    videos = [etat.rafraichir(etat.charger(ident))] if ident else etat.toutes()
    q = quota()
    jusqu = q.get("bloque_jusqu") and datetime.fromisoformat(q["bloque_jusqu"])
    bloque = jusqu and jusqu > maintenant()
    attente = None
    for e in videos:
        r = etat.resume(e)
        base = {"id": e["id"], "etape": r["prochaine_etape"]}
        if r["publiee"] or r["programmee"]:
            continue
        if r["images_manquantes"]:
            n = r["images_manquantes"][0]
            return {**base, "faire": "image", "scene": n,
                    "prompt": histoire.prompts(histoire.scenario(e["id"]))["scenes"][n - 1]["image"]}
        if r["clips_manquants"]:
            if q.get("motif") == "humain":
                attente = attente or {**base, "faire": "prevenir_flow", "restent": r["clips_manquants"]}
                continue
            if bloque:
                attente = attente or {**base, "faire": "attendre", "restent": r["clips_manquants"],
                                      "reprise": jusqu.astimezone(fuseau()).isoformat(timespec="minutes")}
                continue
            libres = [n for n in r["clips_manquants"]
                      if e["scenes"][str(n)]["essais"] < config()["quotas"]["essais_max_par_scene"]]
            if not libres:
                attente = attente or {**base, "faire": "reecrire_scene", "restent": r["clips_manquants"]}
                continue
            n = libres[0]
            p = histoire.prompts(histoire.scenario(e["id"]))["scenes"][n - 1]
            return {**base, "faire": "animation", "scene": n, "duree": p["duree"],
                    "image": str(donnees() / e["scenes"][str(n)]["image"]), "prompt": p["video"]}
        return {**base, "faire": r["prochaine_etape"]}
    return attente or {"faire": "nouvelle_histoire"}

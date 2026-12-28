"""MODULE 6 — Publication : légende, 5 hashtags, étiquette IA, créneau, charge utile Metricool, vérification."""
import re
from datetime import datetime, timedelta
from . import etat, histoire
from .commun import ErreurStudio, config, dossier, ecrire, fuseau, journal, lire, maintenant


def verifier_hashtags(tags):
    c = config()
    if len(tags) != c["hashtags_par_video"] or len(set(tags)) != len(tags):
        raise ErreurStudio(f"Il faut exactement {c['hashtags_par_video']} hashtags différents")
    hors = [t for t in tags if t not in c["hashtags_autorises"]]
    if hors:
        raise ErreurStudio(f"Hashtags hors de ta liste : {' '.join(hors)}")
    return tags


def legende(texte, tags):
    verifier_hashtags(tags)
    if "#" in texte:
        raise ErreurStudio("Les hashtags se mettent dans leur champ, pas dans le texte")
    if not texte.strip():
        raise ErreurStudio("Description vide")
    r = f"{texte.strip()} {' '.join(tags)}"
    if len(r) > 2200:
        raise ErreurStudio("Description trop longue pour TikTok (2200 caractères)")
    return r


def historique():
    return [lire(f) for f in sorted(dossier("publications").glob("*.json"))]


def hashtags_repetitifs(tags):
    derniers = [set(p["hashtags"]) for p in historique()[-3:]]
    return len(derniers) == 3 and all(d == set(tags) for d in derniers)


def creneaux_conseilles():
    """Deux créneaux : activité réelle des abonnés si connue, sinon ceux de la configuration."""
    c = config()["publication"]
    act = (lire(dossier("statistiques") / "dernier.json") or {}).get("activite_paris")
    if not act:
        return c["creneaux_par_defaut"], "créneaux par défaut (pas de statistiques)"
    act = {int(h): v for h, v in act.items()}
    # on publie juste avant : la valeur d'une heure h est l'activité de h et des deux heures suivantes
    val = {h: sum(act.get((h + i) % 24, 0) for i in range(3)) for h in range(7, 22)}
    un = max(val, key=val.get)
    reste = {h: v for h, v in val.items() if abs(h - un) >= c["ecart_min_h"]}
    deux = max(reste, key=reste.get)
    return sorted(f"{h:02d}:00" for h in (un, deux)), "activité mesurée des abonnés"


def preparer(ident, texte, tags, quand, media_url, programmes=()):
    """« programmes » : dates déjà prises dans Metricool (toutes sessions confondues)."""
    e, c, s = etat.rafraichir(etat.charger(ident)), config(), histoire.scenario(ident)
    if not (e["etapes"]["montage"] and e["etapes"]["controle"]):
        raise ErreurStudio("Contrôle qualité non validé : programmation refusée")
    if e["etapes"]["programmee"]:
        raise ErreurStudio("Cette vidéo est déjà programmée")
    if not re.match(r"https://", media_url):
        raise ErreurStudio("Metricool a besoin d'une adresse https publique")
    t = datetime.fromisoformat(quand)
    t = t.replace(tzinfo=fuseau()) if t.tzinfo is None else t.astimezone(fuseau())
    if t < maintenant() + timedelta(minutes=c["publication"]["delai_min_min"]):
        raise ErreurStudio("Horaire passé ou trop proche")
    pris = [datetime.fromisoformat(p) for p in programmes]
    pris = [p.replace(tzinfo=fuseau()) if p.tzinfo is None else p.astimezone(fuseau()) for p in pris]
    if sum(p.date() == t.date() for p in pris) >= c["videos_par_jour"]:
        raise ErreurStudio(f"Déjà {c['videos_par_jour']} vidéos ce jour-là")
    texte_final = legende(texte, tags)
    info = {"autoPublish": True, "draft": False, "text": texte_final, "firstCommentText": "", "media": [media_url],
            "mediaAltText": [], "providers": [{"network": "tiktok"}], "shortener": False, "descendants": [],
            "hasNotReadNotes": False, "videoCoverMilliseconds": s.get("couverture_ms", 1000),
            "publicationDate": {"dateTime": t.strftime("%Y-%m-%dT%H:%M:%S"), "timezone": c["fuseau"]},
            "tiktokData": {"privacyOption": "PUBLIC_TO_EVERYONE", "title": s["titre"][:90], "disableComment": False,
                           "disableDuet": False, "disableStitch": False, "isAigc": True}}
    p = {"id": ident, "hashtags": tags, "date": t.isoformat(), "info": info, "statut": "préparée",
         "avertissements": ["mêmes 5 hashtags que les 3 dernières vidéos"] if hashtags_repetitifs(tags) else []}
    ecrire(dossier("publications") / f"{ident}.json", p)
    journal("publication", f"préparée pour {t.isoformat()}", ident)
    return p


def confirmer(ident, reponse):
    """« reponse » : liste de publications relue depuis Metricool. Rien n'est vrai avant cette relecture."""
    f = dossier("publications") / f"{ident}.json"
    p = lire(f)
    if not p:
        raise ErreurStudio("Publication non préparée")
    liste = reponse.get("data", reponse) if isinstance(reponse, dict) else reponse
    liste = [liste] if isinstance(liste, dict) else liste
    x = next((r for r in liste if r.get("text", "").strip() == p["info"]["text"]), None)
    if not x:
        raise ErreurStudio("Metricool ne connaît pas cette publication : elle n'est PAS programmée")
    pb = []
    if (x.get("tiktokData") or {}).get("isAigc") is not True:
        pb.append("l'étiquette IA n'est pas activée")
    if x["publicationDate"]["dateTime"][:16] != p["info"]["publicationDate"]["dateTime"][:16]:
        pb.append("la date ne correspond pas")
    if not x.get("autoPublish") or x.get("draft"):
        pb.append("publication automatique inactive")
    r = next((r for r in x.get("providers", []) if r["network"] == "tiktok"), None)
    statut = (r or {}).get("status", "")
    if not r:
        pb.append("TikTok absent")
    elif "ERROR" in statut or "FAIL" in statut:
        pb.append(f"échec TikTok : {r.get('detailedStatus')}")
    if pb:
        journal("publication", "PROBLÈME " + " ; ".join(pb), ident)
        raise ErreurStudio("À corriger dans Metricool : " + " ; ".join(pb))
    e = etat.charger(ident)
    e["etapes"]["programmee"] = True
    e["etapes"]["publiee"] = statut == "PUBLISHED"
    p.update(statut="publiée" if statut == "PUBLISHED" else "programmée", metricool_id=x.get("id"),
             video_tiktok=r.get("id") if statut == "PUBLISHED" else None, url=r.get("publicUrl"))
    ecrire(f, p)
    etat.sauver(e)
    journal("publication", p["statut"], ident)
    return p

"""Suivi de chaque vidéo. L'état se vérifie sur les fichiers réels, jamais sur parole."""
import re, unicodedata, zipfile
from .commun import (ErreurStudio, dossier, donnees, ecrire, journal, lire, maintenant, fuseau, verifier_id)

ETAPES = ("scenario", "images", "animations", "montage", "controle", "programmee", "publiee")


def fichier_etat(ident):
    return dossier("etat") / f"{verifier_id(ident)}.json"


def nouvel_id(titre):
    base = unicodedata.normalize("NFKD", titre).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "-", base).strip("-")[:50] or "video"
    ident = f"{maintenant().astimezone(fuseau()):%Y%m%d}-{base}"
    n, res = 2, ident
    while fichier_etat(res).exists():
        res, n = f"{ident}-{n}", n + 1
    return res


def charger(ident):
    e = lire(fichier_etat(ident))
    if e is None:
        raise ErreurStudio(f"Vidéo inconnue : {ident}")
    return e


def sauver(e):
    e["maj"] = maintenant().isoformat(timespec="seconds")
    ecrire(fichier_etat(e["id"]), e)


def creer(ident, titre, n_scenes):
    e = {"id": ident, "titre": titre, "cree": maintenant().isoformat(timespec="seconds"),
         "etapes": {k: False for k in ETAPES},
         "scenes": {str(i): {"image": None, "clip": None, "essais": 0, "echecs": []}
                    for i in range(1, n_scenes + 1)}}
    e["etapes"]["scenario"] = True
    sauver(e)
    journal("etat", "créée", ident)
    return e


def invalider_apres(e, etape):
    """Refaire une étape annule les suivantes : un ancien contrôle ne vaut plus rien."""
    for k in ETAPES[ETAPES.index(etape) + 1:]:
        if k in ("montage", "controle"):
            e["etapes"][k] = False


def rafraichir(e):
    """Recalcule images/animations/montage depuis le disque."""
    d = donnees()
    for s in e["scenes"].values():
        for k in ("image", "clip"):
            if s[k] and not (d / s[k]).is_file():
                s[k] = None
    e["etapes"]["images"] = all(s["image"] for s in e["scenes"].values())
    e["etapes"]["animations"] = all(s["clip"] for s in e["scenes"].values())
    if e["etapes"]["montage"] and not (d / e.get("final", "?")).is_file():
        e["etapes"]["montage"] = e["etapes"]["controle"] = False
    return e


def toutes():
    return [rafraichir(lire(f)) for f in sorted(dossier("etat").glob("*.json")) if f.stem != "quota"]


def resume(e):
    manque = lambda k: [int(n) for n, s in e["scenes"].items() if not s[k]]
    et = e["etapes"]
    suivante = next((k for k in ETAPES if not et[k]), None)
    return {"id": e["id"], "titre": e["titre"], "prochaine_etape": suivante or "terminée",
            "images_manquantes": manque("image"), "clips_manquants": manque("clip"),
            "montee": et["montage"], "controlee": et["controle"],
            "programmee": et["programmee"], "publiee": et["publiee"]}


def sauvegarder():
    """Archive légère (tout sauf les médias) à copier dans un endroit sûr."""
    d = donnees()
    cible = dossier("sauvegardes") / f"studio-{maintenant():%Y%m%d-%H%M%S}.zip"
    with zipfile.ZipFile(cible, "w", zipfile.ZIP_DEFLATED) as z:
        for f in d.rglob("*"):
            if f.suffix in (".json", ".md", ".log") and "sauvegardes" not in f.parts:
                z.write(f, f.relative_to(d))
    return cible

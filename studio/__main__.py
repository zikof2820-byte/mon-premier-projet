"""Commandes : python -m studio <commande>. « python -m studio -h » pour la liste."""
import argparse, json, shutil, sys
from pathlib import Path
from . import controle, etat, histoire, medias, montage, publication, recherche, statistiques
from .commun import DOSSIERS, ErreurStudio, config, donnees, dossier, executer


def j(x):
    print(json.dumps(x, ensure_ascii=False, indent=2, default=str))


def charge(f):
    return json.loads(Path(f).read_text(encoding="utf-8")) if f else None


def init(a):
    for d in DOSSIERS:
        dossier(d)
    r = {"donnees": str(donnees()), "python": sys.version.split()[0], "ffmpeg": shutil.which("ffmpeg"),
         "ffprobe": shutil.which("ffprobe"), "espace_libre_go": round(shutil.disk_usage(donnees()).free / 1e9, 1)}
    if r["ffmpeg"]:
        filtres = executer(["ffmpeg", "-hide_banner", "-filters"]).stdout
        r["filtres_manquants"] = [f for f in ("drawtext", "ebur128", "alimiter", "acrossfade", "freezedetect") if f" {f} " not in filtres]
    r["pret"] = bool(r["ffmpeg"] and r["ffprobe"]) and not r.get("filtres_manquants")
    j(r)


def main():
    for f in (sys.stdout, sys.stderr):
        f.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="studio")
    s = p.add_subparsers(dest="cmd", required=True)

    def cmd(nom, aide, fn, *args):
        q = s.add_parser(nom, help=aide)
        for x in args:
            q.add_argument(x, **({"default": None} if x.startswith("-") else {}))
        q.set_defaults(fn=fn)

    cmd("init", "crée les dossiers et vérifie l'outillage", init)
    cmd("statut", "où en est chaque vidéo", lambda a: j({"videos": [etat.resume(e) for e in etat.toutes()], "quota": {k: v for k, v in medias.quota().items() if k != "generations"}}))
    cmd("suite", "la prochaine action à faire", lambda a: j(medias.prochaine_action(a.id)), "--id")
    cmd("idees", "note et classe des idées (JSON)", lambda a: j(recherche.comparer(charge(a.fichier))), "fichier")
    cmd("verifier-scenario", "valide sans enregistrer", lambda a: j(dict(zip(("erreurs", "avertissements"), histoire.valider(charge(a.fichier))))), "fichier")
    cmd("scenario", "enregistre un scénario et crée les prompts", lambda a: j(dict(zip(("id", "avertissements"), histoire.enregistrer(charge(a.fichier))))), "fichier")
    cmd("prompts", "affiche les prompts", lambda a: j(histoire.prompts(histoire.scenario(a.id))), "id")
    cmd("image", "dépose l'image d'une scène", lambda a: print(medias.deposer_image(a.id, a.scene, a.fichier)), "id", "scene", "fichier")
    cmd("clip", "dépose l'animation d'une scène", lambda a: print(medias.deposer_clip(a.id, a.scene, a.fichier)), "id", "scene", "fichier")
    cmd("echec", "signale un échec Gemini", lambda a: j(medias.signaler_echec(a.id, a.scene, a.message, a.reprise)), "id", "scene", "message", "--reprise")
    cmd("debloquer", "lève un blocage après intervention", lambda a: medias.debloquer())
    cmd("musique", "ajoute une musique au catalogue", lambda a: j(montage.ajouter_musique(a.fichier, a.ambiance, a.droits)), "fichier", "ambiance", "droits")
    cmd("monter", "monte la vidéo", lambda a: j(dict(zip(("fichier", "mesures"), montage.monter(a.id)))), "id")
    cmd("controler", "contrôle qualité", lambda a: j(controle.controler(a.id, charge(a.avis))), "id", "--avis")
    cmd("creneaux", "horaires conseillés", lambda a: j(dict(zip(("creneaux", "source"), publication.creneaux_conseilles()))))

    def prep(a):
        sc = histoire.scenario(a.id)
        pris = [x["publicationDate"]["dateTime"] for x in (charge(a.programmes) or {}).get("data", [])]
        j(publication.preparer(a.id, sc["description"], sc["hashtags"], a.quand, a.url, pris))
    cmd("publier", "prépare la publication Metricool", prep, "id", "quand", "url", "--programmes")
    cmd("confirmer", "vérifie la relecture Metricool", lambda a: j(publication.confirmer(a.id, charge(a.fichier))), "id", "fichier")

    def stats(a):
        statistiques.importer(*(charge(x) for x in (a.videos, a.retention, a.compte, a.activite)))
        print(statistiques.rapport())
    cmd("stats", "importe les statistiques et écrit le rapport", stats, "videos", "--retention", "--compte", "--activite")
    cmd("sauvegarder", "archive l'état", lambda a: print(etat.sauvegarder()))
    a = p.parse_args()
    try:
        a.fn(a)
        ok = True
    except ErreurStudio as x:
        print(f"ERREUR : {x}", file=sys.stderr)
        ok = False
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

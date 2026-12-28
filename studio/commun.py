"""Socle : chemins, configuration, sauvegarde atomique, journal, sondes ffmpeg."""
import json, os, re, subprocess, time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

RACINE = Path(__file__).resolve().parent.parent
DOSSIERS = ("scenarios", "images", "animations", "musiques", "effets", "videos_finales",
            "publications", "statistiques", "journaux", "etat", "sauvegardes")


class ErreurStudio(Exception):
    """Règle non respectée ou fichier invalide : le message dit quoi corriger."""


def donnees():
    return Path(os.environ.get("STUDIO_DONNEES", RACINE / "donnees"))


def dossier(nom, ident=None):
    d = donnees() / nom
    if ident:
        verifier_id(ident)
        d = d / ident
    d.mkdir(parents=True, exist_ok=True)
    return d


def verifier_id(ident):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,79}", ident or ""):
        raise ErreurStudio(f"Identifiant invalide : {ident!r}")
    return ident


def config():
    c = json.loads((RACINE / "config.json").read_text(encoding="utf-8"))
    local = RACINE / "config.local.json"
    if local.exists():
        for k, v in json.loads(local.read_text(encoding="utf-8")).items():
            c[k] = {**c[k], **v} if isinstance(v, dict) and isinstance(c.get(k), dict) else v
    return c


def fuseau():
    return ZoneInfo(config()["fuseau"])


def maintenant():
    return datetime.now(timezone.utc)


def lire(chemin, defaut=None):
    chemin = Path(chemin)
    if not chemin.exists():
        return defaut
    return json.loads(chemin.read_text(encoding="utf-8"))


def ecrire(chemin, objet):
    """Écriture atomique : une coupure de courant ne laisse jamais un fichier à moitié écrit."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_name(chemin.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(objet, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    for essai in range(5):  # sous Windows, un antivirus peut verrouiller le fichier un instant
        try:
            os.replace(tmp, chemin)
            return
        except PermissionError:
            if essai == 4:
                raise
            time.sleep(0.2)


SECRETS = re.compile(r"(AIza[\w-]{20,}|sk-[\w-]{16,}|gh[pousr]_\w{20,}|Bearer\s+\S+|"
                     r"(?i:(?:api[_-]?key|token|password|mot de passe)\s*[=:]\s*)\S+)")


def journal(module, message, ident=None):
    ligne = f"{maintenant().isoformat(timespec='seconds')} [{module}] {ident or '-'} {message}"
    ligne = SECRETS.sub("***", ligne).replace("\n", " ")
    f = dossier("journaux") / f"{maintenant():%Y-%m-%d}.log"
    with open(f, "a", encoding="utf-8") as h:
        h.write(ligne + "\n")


def executer(cmd, cwd=None):
    r = subprocess.run([str(x) for x in cmd], cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode:
        raise ErreurStudio(f"{cmd[0]} a échoué : {r.stderr.strip()[-900:]}")
    return r


def sonder(fichier):
    fichier = Path(fichier)
    if not fichier.is_file() or fichier.stat().st_size == 0:
        raise ErreurStudio(f"Fichier absent ou vide : {fichier}")
    r = executer(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", fichier])
    d = json.loads(r.stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    return {"duree": float(d["format"].get("duration") or 0),
            "largeur": v and v["width"], "hauteur": v and v["height"],
            "codec": v and v["codec_name"], "pixels": v and v.get("pix_fmt"), "audio": bool(a)}


def sonie(fichier):
    """(LUFS intégrés, crête vraie dBTP). None quand il n'y a rien d'audible."""
    r = executer(["ffmpeg", "-hide_banner", "-nostats", "-i", fichier, "-vn", "-af",
                  "ebur128=peak=true", "-f", "null", "-"])
    fin = r.stderr[r.stderr.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", fin)
    p = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", fin)
    val = lambda m: None if not m or m[1] == "-inf" else float(m[1])
    lufs = val(i)
    return (None if lufs is None or lufs <= -69 else lufs), val(p)

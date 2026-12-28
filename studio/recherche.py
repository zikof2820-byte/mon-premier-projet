"""MODULE 1 — Recherche : notation des idées, sources obligatoires, anti-répétition."""
import re, unicodedata
from .commun import ErreurStudio, config, dossier, ecrire, journal, lire, maintenant

# Le poids va aux deux points faibles mesurés : le départ avant 3 s, et l'abonnement.
CRITERES = {"choc_3_secondes": 3, "comprehension_immediate": 2, "suspense": 2,
            "debat_commentaires": 1, "envie_de_s_abonner": 3, "originalite": 2}
VIDES = set("le la les un une des de du et a au aux en dans sur pour par que qui il elle son sa ses ce "
            "cette est mais avec sans plus pas ne se tout toute leur l d s c n qu j m t y on ils elles".split())


def mots(texte):
    t = unicodedata.normalize("NFKD", re.sub(r"#\w+", " ", texte)).encode("ascii", "ignore").decode().lower()
    return {w for w in re.findall(r"[a-z]{3,}", t) if w not in VIDES}


def ressemblance(a, b):
    a, b = mots(a), mots(b)
    return len(a & b) / min(len(a), len(b)) if a and b else 0.0


def noter(idee, deja_faites=()):
    for k in ("titre", "resume", "accroche", "sources", "notes"):
        if not idee.get(k):
            raise ErreurStudio(f"Idée incomplète : « {k} » manque")
    for s in idee["sources"]:
        if not re.match(r"https?://", s.get("url", "")) or not s.get("mecanisme"):
            raise ErreurStudio("Chaque source doit avoir une url et le mécanisme observé")
    if set(idee["notes"]) != set(CRITERES):
        raise ErreurStudio(f"Critères attendus : {', '.join(CRITERES)}")
    if any(not 0 <= n <= 10 for n in idee["notes"].values()):
        raise ErreurStudio("Les notes vont de 0 à 10")
    note = sum(idee["notes"][k] * p for k, p in CRITERES.items()) / sum(CRITERES.values())
    texte = f"{idee['titre']} {idee['resume']}"
    proche = max(((ressemblance(texte, d), d) for d in deja_faites), default=(0, ""))
    raisons = []
    if note < config()["histoire"]["note_minimale"]:
        raisons.append(f"note {note:.1f} sous le minimum")
    if idee["notes"]["choc_3_secondes"] < 8:
        raisons.append("accroche trop faible (< 8)")
    if proche[0] >= 0.5:
        raisons.append(f"trop proche de : {proche[1][:80]}")
    return {"titre": idee["titre"], "note": round(note, 2), "retenue": not raisons, "raisons": raisons}


def deja_faites():
    vues = [v["legende"] for v in (lire(dossier("statistiques") / "dernier.json") or {}).get("videos", [])]
    sc = [lire(f) for f in dossier("scenarios").glob("*.json")]
    return vues + [f"{s['titre']} {s.get('resume', '')}" for s in sc]


def comparer(idees):
    faites = deja_faites()
    r = sorted((noter(i, faites) for i in idees), key=lambda x: (-x["retenue"], -x["note"]))
    ecrire(dossier("statistiques") / f"idees-{maintenant():%Y%m%d-%H%M%S}.json", {"idees": idees, "classement": r})
    journal("recherche", f"{len(r)} idées comparées, {sum(x['retenue'] for x in r)} retenues")
    return r

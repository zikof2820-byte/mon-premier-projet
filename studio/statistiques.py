"""MODULE 7 — Analyse : importe les réponses de Windsor, classe par abonnés gagnés, écrit un rapport."""
from collections import defaultdict
from datetime import datetime, timezone
from statistics import median
from .commun import ErreurStudio, config, dossier, ecrire, fuseau, journal, lire, maintenant


def _lignes(x):
    return x.get("data", []) if isinstance(x, dict) else (x or [])


def importer(videos, retention=None, compte=None, activite=None):
    """L'heure d'activité est supposée UTC, comme les dates de publication (vérifiées contre Metricool)."""
    decalage = int(maintenant().astimezone(fuseau()).utcoffset().total_seconds() // 3600)
    courbes = defaultdict(dict)
    for r in _lignes(retention):
        if r.get("video_view_retention_second") is not None:
            courbes[r["video_id"]][int(float(r["video_view_retention_second"]))] = r["video_view_retention_percentage"]
    vs = []
    for r in _lignes(videos):
        n, vues, ret = r.get("video_new_followers"), r.get("video_views_count") or 0, courbes[r["video_id"]]
        t = datetime.fromisoformat(r["video_create_datetime"]).replace(tzinfo=timezone.utc)  # Windsor donne de l'UTC
        vs.append({"video": r["video_id"], "publiee": t.astimezone(fuseau()).isoformat(), "legende": r["video_caption"],
                   "duree": r["video_duration"], "vues": vues, "abonnes": n,
                   "abonnes_pour_1000": round(1000 * n / vues, 1) if vues and n is not None else None,
                   "temps_moyen": r["video_average_time_watched"], "completion": r["video_full_watched_rate"],
                   "reste_3s": ret.get(3), "reste_10s": ret.get(10), "reste_30s": ret.get(30),
                   "jaime": r["video_likes"], "commentaires": r["video_comments"], "partages": r["video_shares"],
                   "favoris": r["video_favorites"], "age_h": round((maintenant() - t).total_seconds() / 3600)})
    if not vs:
        raise ErreurStudio("Aucune vidéo dans ces données")
    heures = defaultdict(list)
    for r in _lignes(activite):
        if r.get("audience_activity_hour") is not None:
            heures[(int(r["audience_activity_hour"]) + decalage) % 24].append(r["audience_activity_count"])
    suivi = [(r["date"], r["total_followers_count"]) for r in _lignes(compte) if r.get("total_followers_count")]
    res = {"releve": maintenant().isoformat(timespec="seconds"), "abonnes": sorted(suivi)[-1][1] if suivi else None,
           "suivi": sorted(suivi), "videos": sorted(vs, key=lambda v: v["publiee"]),
           "activite_paris": {h: round(sum(x) / len(x), 1) for h, x in sorted(heures.items())}}
    ecrire(dossier("statistiques") / f"releve-{maintenant():%Y%m%d-%H%M%S}.json", res)
    ecrire(dossier("statistiques") / "dernier.json", res)
    journal("statistiques", f"{len(vs)} vidéos importées, {res['abonnes']} abonnés")
    return res


def rapport(r=None):
    r = r or lire(dossier("statistiques") / "dernier.json")
    if not r:
        raise ErreurStudio("Importe d'abord des statistiques")
    pc = lambda x: "—" if x is None else f"{100 * x:.0f} %"
    mures = [v for v in r["videos"] if v["age_h"] >= 48 and v["vues"] >= 500 and v["abonnes_pour_1000"] is not None]
    L = [f"# Analyse du compte {config()['compte']}", "", f"Relevé du {datetime.fromisoformat(r['releve']).astimezone(fuseau()):%d/%m/%Y à %H:%M}", ""]
    if r["abonnes"]:
        L.append(f"**{r['abonnes']} abonnés**, objectif {config()['objectif_abonnes']}.")
        s = r["suivi"][-8:]
        if len(s) > 1:
            j = (datetime.fromisoformat(s[-1][0]) - datetime.fromisoformat(s[0][0])).days
            L.append(f"Rythme récent : {(s[-1][1] - s[0][1]) / max(1, j):.0f} abonnés par jour sur {j} jours.")
    L += ["", "| Publiée | Vidéo | Vues | Abonnés | Abonnés / 1000 vues | Restent à 3 s | à 10 s | à 30 s | Complétion |",
          "|---|---|--:|--:|--:|--:|--:|--:|--:|"]
    for v in sorted(r["videos"], key=lambda v: -(v["abonnes"] or 0)):
        jeune = " (récente)" if v["age_h"] < 48 else ""
        titre = v["legende"].split("#")[0].strip().replace("|", "/")[:60]
        L.append(f"| {v['publiee'][5:16].replace('T', ' ')} | {titre}{jeune} | {v['vues']} | {v['abonnes']} | "
                 f"{v['abonnes_pour_1000']} | {pc(v['reste_3s'])} | {pc(v['reste_10s'])} | {pc(v['reste_30s'])} | {pc(v['completion'])} |")
    if len(mures) >= 4:
        m3, m10 = median(v["reste_3s"] or 0 for v in mures), median(v["reste_10s"] or 0 for v in mures)
        L += ["", "## Repères", "", f"Calculés sur {len(mures)} vidéos de plus de 48 h et 500 vues : peu de données, à confirmer.", "",
              f"- Médiane : {pc(m3)} encore là à 3 s, {pc(m10)} à 10 s, "
              f"{median(v['abonnes_pour_1000'] for v in mures)} abonnés pour 1000 vues.",
              f"- À battre : {pc(max(v['reste_3s'] or 0 for v in mures))} à 3 s et {max(v['abonnes_pour_1000'] for v in mures)} abonnés pour 1000 vues."]
    f = dossier("statistiques") / "rapport.md"
    f.write_text("\n".join(L) + "\n", encoding="utf-8")
    return f

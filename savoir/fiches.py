"""Fiche de jeu d'un Brawler, ou duel entre deux : python fiches.py Piper ; python fiches.py Piper El Primo ; python fiches.py --tableau

Trois sortes d'informations, toujours séparées : les chiffres (importés), ce qui en est déduit par calcul, et le plan de jeu écrit à la main.
Rien de tout cela ne prouve qu'ARENA AI sait jouer le Brawler : voir l'échelle de MAITRISE.md.
"""
import json
import math
import sys
from functools import lru_cache
from pathlib import Path

from importer import accord, lire_degats, simple

ICI = Path(__file__).parent
CLASSES = dict(tank="Tank", assassin="Assassin", artillery="Lanceur", controller="Contrôleur", support="Soutien", damage="Dégâts", marksman="Tireur d'élite")
ENTRE_TIRS = .5        # secondes entre deux tirs d'affilée : ordre de grandeur, pas une mesure
LIBELLES = dict(vie="vie", vitesse="vitesse", portee="portée", degats="dégâts")
NIVEAUX = ("inconnu", "chiffres en partie incertains", "chiffres et capacités connus", "plan de jeu écrit, pas vérifié", "essayé en simulation", "vérifié sur de vraies parties")


def nb(v, chiffres=2):
    return f"{round(v, chiffres):g}".replace(".", ",")


@lru_cache(1)
def tout():
    r = json.loads((ICI / "brawlers.json").read_text(encoding="utf-8"))
    return {b["nom"]: b for b in r["brawlers"]}, json.loads((ICI / "plans.json").read_text(encoding="utf-8"))["plans"], r["sans_donnees"]


def trouver(nom):
    for b in tout()[0].values():
        if simple(nom) in (simple(b["nom"]), simple(b["nom_fr"])):
            return b
    return None


def degats_pleins(b):
    """Dégâts d'une attaque qui touche en entier. None quand les deux sources se contredisent trop pour conclure."""
    a = b["attaque"]
    if not a["degats"] or not a["fois"]:
        return None
    autre = lire_degats(b["autre_source"].get("degats"))[1]
    return None if autre and accord(a["degats"], autre, .25) != "confirmé" else a["degats"] * a["fois"]


def distance(b):
    """(mini, maxi en cases, pourquoi) : d'où tirer, d'après la forme de l'attaque."""
    a, p = b["attaque"], b["attaque"]["portee"]
    if not p:
        return None
    if "par-dessus les murs" in a["mecaniques"]:
        return .6 * p, p, "son tir passe par-dessus les murs : rester à l'abri derrière"
    if a["degats_selon_distance"] and a["degats_selon_distance"][0] < a["degats_selon_distance"][1]:
        return .85 * p, p, f"au contact il ne fait que {a['degats_selon_distance'][0]} % de ses dégâts, 100 % de loin"
    if a["degats_selon_distance"]:
        return 0, .4 * p, f"de loin il ne fait plus que {a['degats_selon_distance'][1]} % de ses dégâts"
    if p <= 4.5:
        return 0, p, "portée très courte : approcher caché, puis rester collé"
    if a["gerbe"]:
        return 0, .5 * p, "ses projectiles s'écartent : de loin, une partie passe à côté"
    return .7 * p, .95 * p, "assez loin pour esquiver, assez près pour toucher"


def tirs_pour_eliminer(a, b):
    d = degats_pleins(a)
    return math.ceil(b["vie"] / d) if d else None


def duree(a, b):
    """Secondes pour éliminer b si tout touche, munitions pleines au départ."""
    n = tirs_pour_eliminer(a, b)
    if n is None or not a["attaque"]["recharge"]:
        return None
    m = a["attaque"]["munitions"] or 3
    return ENTRE_TIRS * (min(n, m) - 1) + max(0, n - m) * max(ENTRE_TIRS, a["attaque"]["recharge"])


def duel(a, b):
    """Calcul seul : tout touche, sans soin, gadget, Super ni mur."""
    out = []
    for x, y in ((a, b), (b, a)):
        n, t = tirs_pour_eliminer(x, y), duree(x, y)
        out.append(f"{x['nom']} élimine {y['nom']} en {n} attaque{'s' * (n > 1)} qui touchent, environ {nb(t, 1)} s." if t is not None
                   else f"Dégâts de {x['nom']} trop incertains pour calculer.")
    pa, pb = a["attaque"]["portee"], b["attaque"]["portee"]
    if pa and pb and abs(pa - pb) >= .7:
        l, c = (a, b) if pa > pb else (b, a)
        ecart = abs(pa - pb)
        out.append(f"{l['nom']} touche {nb(ecart, 1)} cases plus loin. {c['nom']} met {nb(ecart / c['vitesse'], 1)} s à combler cet écart si {l['nom']} ne recule pas.")
    elif pa and pb:
        out.append("Même portée : l'avantage va à celui qui a ses munitions et un mur à côté.")
    for x, y in ((a, b), (b, a)):
        q = x["attaque"]["degats_selon_distance"]
        if q and q[0] < q[1] and tirs_pour_eliminer(x, y):
            out.append(f"Ce compte vaut de loin : au contact, il faudrait {math.ceil(y['vie'] / (degats_pleins(x) * q[0] / 100))} attaques à {x['nom']}.")
        fuite = [m for m in ("saute", "fonce", "téléporte", "invisible") if m in x["super"]["mecaniques"]]
        if fuite and (x["attaque"]["portee"] or 9) < (y["attaque"]["portee"] or 0) - .7:
            out.append(f"Attention au Super de {x['nom']} ({', '.join(fuite)}) : il annule l'avantage de distance de {y['nom']}.")
    return out


def niveau(b):
    """De 0 à 5. Les niveaux 4 et 5 demandent des essais mesurés : aucun Brawler ne les a."""
    if b["nom"] in tout()[1]:
        return 3
    return 1 if "en désaccord" in b["verification"].values() else 2


def fiche(b):
    n = nb
    a, s, plein, d = b["attaque"], b["super"], degats_pleins(b), distance(b)
    cap = lambda c: c["nom"] + (f" ({', '.join(c['mecaniques'])})" if c["mecaniques"] else "")
    lignes = [f"{b['nom']}" + (f" ({b['nom_fr']} en français)" if simple(b["nom_fr"]) != simple(b["nom"]) else "") + f", {CLASSES[b['classe']]}",
              f"Maîtrise : {niveau(b)} sur 5, {NIVEAUX[niveau(b)]}", "", "CHIFFRES (niveau 1)",
              f"  Vie {b['vie']}, vitesse {n(b['vitesse'])} cases par seconde",
              f"  Attaque « {cap(a)} » : portée {n(a['portee']) if a['portee'] else 'inconnue'}, " + (f"{plein} dégâts si tout touche" if plein else "dégâts à vérifier en jeu")
              + (f", une munition toutes les {n(a['recharge'])} s" if a["recharge"] else ""),
              f"  Super « {cap(s)} »", f"  Gadgets : {' ; '.join(map(cap, b['gadgets']))}", f"  Pouvoirs star : {' ; '.join(map(cap, b['pouvoirs_star']))}",
              f"  Hypercharge : {cap(b['hypercharge']) if b['hypercharge'] else 'aucune'}"]
    if b["autre_source"]:
        lignes.append("  À vérifier en jeu, les sources se contredisent : " + ", ".join(f"{LIBELLES[c]} (autre source : {v if isinstance(v, str) else n(v)})" for c, v in b["autre_source"].items()))
    lignes += ["", "DÉDUIT PAR CALCUL"]
    if d:
        lignes.append(f"  Tirer entre {n(round(d[0], 1))} et {n(round(d[1], 1))} cases : {d[2]}.")
    if plein:
        lignes.append(f"  Rafale complète : {plein * (a['munitions'] or 3)} dégâts, puis il faut recharger.")
    p = tout()[1].get(b["nom"])
    lignes += ["", "PLAN DE JEU"] + ([f"  {t} : {p[c]}" for c, t in (("role", "Rôle"), ("placement", "Placement"), ("attaque", "Attaque"), ("super", "Super"), ("capacites", "Capacités"), ("eviter", "À éviter"))]
                                    if p else ["  Pas encore écrit : ARENA AI connaît ses chiffres, pas encore sa façon de jouer."])
    return "\n".join(lignes)


def tableau():
    base, plans, sans = tout()
    compte = [sum(niveau(b) == k for b in base.values()) for k in range(6)]
    compte[0] = len(sans)
    lignes = ["# Que sait ARENA AI de chaque Brawler ?", "",
              "Tableau écrit par `python savoir/fiches.py --tableau`. **Connaître les chiffres d'un Brawler n'est pas savoir le jouer.** Un Brawler ne sera dit maîtrisé qu'au niveau 5.", "",
              "| Niveau | Ce que cela veut dire | Brawlers |", "|---|---|---|"]
    lignes += [f"| {k} | {t[0].upper() + t[1:]} | {compte[k]} |" for k, t in enumerate(NIVEAUX)]
    lignes += ["", f"Niveau 0 : {', '.join(sans)}. Ils manquent dans la source.", "",
               "« À vérifier » : les deux sources ne donnent pas le même chiffre. Une capture de la page du Brawler dans le jeu suffit à trancher.", "",
               "| Brawler | Rôle | Niveau | Portée | Attaque par-dessus les murs | À vérifier |", "|---|---|---|---|---|---|"]
    for b in base.values():
        a = b["attaque"]
        lignes.append(f"| {b['nom']} | {CLASSES[b['classe']]} | {niveau(b)} | {nb(a['portee']) if a['portee'] else '?'} | "
                      f"{'oui' if 'par-dessus les murs' in a['mecaniques'] else ''} | {', '.join(LIBELLES[c] for c in b['autre_source'])} |")
    return "\n".join(lignes) + "\n"


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if sys.argv[1:] == ["--tableau"]:
        (ICI / "MAITRISE.md").write_text(tableau(), encoding="utf-8")
        print("MAITRISE.md écrit")
    else:
        choisis, mots = [], sys.argv[1:]
        while mots:                 # « El Primo » compte deux mots
            k = next((k for k in (3, 2, 1) if trouver(" ".join(mots[:k]))), None)
            if k is None:
                raise SystemExit(f"Brawler inconnu : {mots[0]}")
            choisis.append(trouver(" ".join(mots[:k])))
            mots = mots[k:]
        print("\n\n".join(map(fiche, choisis[:1] if len(choisis) == 1 else [])) or "\n".join(duel(*choisis[:2])) if choisis else __doc__)

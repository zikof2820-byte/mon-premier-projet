"""MODULE 2 — Histoire : validation du scénario et écriture des prompts image et vidéo."""
import re
from . import etat
from .commun import ErreurStudio, config, dossier, ecrire, journal, lire

RESPECT = "(Respect the appropriate dialogue for each corresponding character)"
STYLE = ("Realistic 3D CGI animated-film look, human bodies with fruit heads, stem and leaf always visible, slim "
         "characters of normal height, slightly wide shot, cinematic lighting, vertical 9:16. No text, no name, no logo, "
         "no black outline, no comic or cel-shaded look. 8K resolution, ultra high quality, sharp detail.")
SON = ("Audio: only the characters' voices and realistic sound effects of the action. "
       "Absolutely no music, no piano, no background score, no melody. No subtitles.")


def valider(s):
    """Renvoie (erreurs, avertissements)."""
    c, e, w = config()["histoire"], [], []
    for k in ("titre", "resume", "accroche", "question_finale", "personnages", "decors", "scenes"):
        if not s.get(k):
            e.append(f"« {k} » manque")
    if e:
        return e, w
    persos, scenes = s["personnages"], s["scenes"]
    for n, p in persos.items():
        for k in ("apparence", "tenue", "voix"):
            if not p.get(k):
                e.append(f"{n} : « {k} » manque (nécessaire à la continuité)")
    if not c["scenes_min"] <= len(scenes) <= c["scenes_max"]:
        e.append(f"{len(scenes)} scènes : il en faut {c['scenes_min']} à {c['scenes_max']}")
    total = 0
    for i, sc in enumerate(scenes, 1):
        for k in ("decor", "presents", "action", "camera", "apport"):
            if not sc.get(k):
                e.append(f"Scène {i} : « {k} » manque")
        d = sc.get("duree", 10)
        total += d
        if not 3 <= d <= 10:
            e.append(f"Scène {i} : {d} s, Gemini accepte 3 à 10 s")
        if sc.get("decor") and sc["decor"] not in s["decors"]:
            e.append(f"Scène {i} : décor inconnu « {sc['decor']} »")
        for p in sc.get("presents", []):
            if p not in persos:
                e.append(f"Scène {i} : personnage inconnu « {p} »")
        n = 0
        for r in sc.get("dialogue", []):
            if r["qui"] not in sc.get("presents", []):
                e.append(f"Scène {i} : {r['qui']} parle sans être dans l'image")
            n += len(re.findall(r"[\wÀ-ÿ'’-]+", r["texte"]))
        if n > c["mots_max_par_scene"] * d / 10:
            e.append(f"Scène {i} : {n} mots, trop pour {d} s")
    if not c["duree_min_s"] <= total <= c["duree_max_s"]:
        e.append(f"Durée totale {total} s hors limites")
    elif not c["duree_habituelle_s"][0] <= total <= c["duree_habituelle_s"][1]:
        w.append(f"Durée {total} s hors du format habituel (1 min 20 à 1 min 40)")
    if not scenes[0].get("dialogue"):
        e.append("Scène 1 : le choc doit être dit dès la première phrase, pas de scène muette")
    if not s["question_finale"].strip().endswith("?"):
        e.append("La question finale doit être une question")
    return e, w


def enregistrer(s):
    e, w = valider(s)
    if e:
        raise ErreurStudio("Scénario refusé :\n- " + "\n- ".join(e))
    ident = s.get("id") or etat.nouvel_id(s["titre"])
    if etat.fichier_etat(ident).exists():
        raise ErreurStudio(f"{ident} existe déjà")
    s["id"] = ident
    ecrire(dossier("scenarios") / f"{ident}.json", s)
    etat.creer(ident, s["titre"], len(s["scenes"]))
    ecrire(dossier("scenarios", ident) / "prompts.json", prompts(s))
    journal("histoire", "scénario enregistré", ident)
    return ident, w


def scenario(ident):
    s = lire(dossier("scenarios") / f"{ident}.json")
    if not s:
        raise ErreurStudio(f"Pas de scénario pour {ident}")
    return s


def _fiche(n, p):
    return f"{n}: {p['apparence']}, wearing {p['tenue']}"


def prompts(s):
    persos = s["personnages"]
    ref = "Character reference sheet, all characters standing side by side, full body, neutral background. " \
          + ". ".join(_fiche(n, p) for n, p in persos.items()) + ". " + STYLE
    out = {"reference": ref, "scenes": []}
    for i, sc in enumerate(s["scenes"], 1):
        pres = sc["presents"]
        img = (f"Scene {i}, same characters, faces, hair and outfits as the reference sheet. "
               f"Setting: {s['decors'][sc['decor']]}. Characters: {'. '.join(_fiche(n, persos[n]) for n in pres)}. "
               f"Moment: {sc['action']}. Framing: {sc['camera']}. {STYLE}")
        dial = sc.get("dialogue", [])
        lignes, qui_dit = [], []
        for r in dial:
            v = persos[r["qui"]]["voix"]
            lignes.append(f"{r['qui']} ({v}{', ' + r['ton'] if r.get('ton') else ''}) says in French: « {r['texte']} »"
                          + (f" [{r['puis']}]" if r.get("puis") else ""))
            qui_dit.append(f"{r['qui']} says only « {r['texte']} »")
        fin = ("; ".join(qui_dit) + ". Everyone else keeps their mouth closed.") if dial \
            else "Nobody speaks, all mouths stay closed."
        vid = (f"{RESPECT} {sc['action']}. Camera: {sc['camera']}. " + " ".join(lignes)
               + f" Natural movement, stable faces and outfits, no morphing. {SON} {fin}")
        out["scenes"].append({"scene": i, "duree": sc.get("duree", 10), "image": img, "video": vid})
    out["couverture"] = (f"Vertical 9:16 cover using the same characters as the reference sheet. {s['accroche']} "
                         f"Big readable title: \"{s['titre']}\". " + STYLE.replace("No text, no name, no logo", "No other text, no logo"))
    return out

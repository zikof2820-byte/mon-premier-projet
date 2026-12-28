"""MODULE 5 — Montage : assemblage, voix homogènes, effets, musique à 25/30 % depuis 00:00, textes."""
import re, shutil, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from . import etat, histoire
from .commun import (ErreurStudio, RACINE, config, donnees, dossier, executer, journal, lire, sonder, sonie)


def catalogue():
    return lire(dossier("musiques") / "catalogue.json") or {}


def ajouter_musique(source, ambiance, droits):
    """« droits » dit d'où vient l'autorisation d'usage. Sans elle, la musique est refusée."""
    from .commun import ecrire
    if not (droits or "").strip():
        raise ErreurStudio("Précise les droits d'utilisation de cette musique")
    source = Path(source)
    if not sonder(source)["audio"]:
        raise ErreurStudio("Ce fichier ne contient pas de son")
    cible = dossier("musiques") / source.name
    if source.resolve() != cible.resolve():
        shutil.copy2(source, cible)
    c, (lufs, _) = catalogue(), sonie(cible)
    if lufs is None:
        raise ErreurStudio("Musique silencieuse")
    forte = lufs >= config()["musique"]["seuil_forte_lufs"]
    c[cible.name] = {"ambiance": ambiance, "droits": droits, "duree": round(sonder(cible)["duree"], 2),
                     "lufs": lufs, "intensite": "forte" if forte else "douce"}
    ecrire(dossier("musiques") / "catalogue.json", c)
    return c[cible.name]


def plan_musique(m, duree):
    """Règles de Flow : début à 00:00, seule la fin est coupée, jamais d'accélération."""
    cfg, cat = config()["musique"], catalogue()
    noms = [m["fichier"]] + ([m["complement"]] if m.get("complement") else [])
    for n in noms:
        if n not in cat:
            raise ErreurStudio(f"Musique absente du catalogue : {n}")
    intensite = m.get("intensite") or cat[noms[0]]["intensite"]
    if intensite not in ("forte", "douce"):
        raise ErreurStudio("L'intensité est « forte » ou « douce »")
    croise = 1.5 if len(noms) == 2 else 0
    dispo = sum(cat[n]["duree"] for n in noms) - croise
    if dispo < duree - 0.05:
        raise ErreurStudio(f"Musique trop courte ({dispo:.1f} s pour {duree:.1f} s) : choisis un morceau plus long "
                           "ou ajoute un « complement » (elle ne sera ni accélérée ni bouclée)")
    return {"fichiers": noms, "intensite": intensite, "volume": cfg[f"volume_{intensite}"], "debut": 0.0,
            "fin": round(duree, 3), "coupe_a_la_fin": round(max(0, dispo - duree), 3), "croise": croise}


def _texte(t, largeur=22):
    t = re.sub(r"[^\w\s'’.,!?…:;«»()€%·\-À-ÿœŒ]", "", t).strip()
    lignes = [""]
    for mot in t.split():
        if lignes[-1] and len(lignes[-1]) + len(mot) + 1 > largeur:
            lignes.append(mot)
        else:
            lignes[-1] = (lignes[-1] + " " + mot).strip()
    return "\n".join(lignes)


def _clip(src, sc, dst, tmp):
    """Un clip mis au format, coupé si besoin, voix ramenées au même niveau."""
    c, v = config(), config()["video"]
    info = sonder(src)
    debut, fin = sc.get("coupe", [0, min(info["duree"], sc.get("duree", 10) + 0.05)])
    if not 0 <= debut < fin <= info["duree"] + 0.1:
        raise ErreurStudio(f"Coupe impossible {debut}-{fin} s dans {Path(src).name}")
    d = round((fin - debut) * v["ips"]) / v["ips"]
    brut = tmp / f"{Path(dst).stem}.wav"
    executer(["ffmpeg", "-v", "error", "-y", "-ss", debut, "-t", d, "-i", src, "-vn", "-ac", 2, "-ar", 48000, brut])
    lufs, crete = sonie(brut)
    gain = 0.0 if lufs is None or lufs < -45 else max(-15, min(15, c["audio"]["cible_voix_lufs"] - lufs))
    vf = (f"scale={v['largeur']}:{v['hauteur']}:force_original_aspect_ratio=increase:flags=lanczos,"
          f"crop={v['largeur']}:{v['hauteur']},setsar=1,fps={v['ips']},format=yuv420p")
    tr = sc.get("transition", "coupe")
    if tr == "fondu_noir":
        vf += f",fade=t=out:st={d - 0.35:.3f}:d=0.35"
    elif tr != "coupe":
        raise ErreurStudio(f"Transition inconnue : {tr}")
    af = (f"volume={gain:.2f}dB,alimiter=limit=0.89:level=false,apad,atrim=0:{d:.5f},"
          f"afade=t=in:d=0.02,afade=t=out:st={d - 0.03:.3f}:d=0.03")
    executer(["ffmpeg", "-v", "error", "-y", "-ss", debut, "-t", d, "-i", src, "-i", brut, "-map", "0:v", "-map", "1:a",
              "-vf", vf, "-af", af, "-frames:v", round(d * v["ips"]), "-c:v", "libx264", "-preset", "veryfast",
              "-crf", 14, "-c:a", "pcm_s16le", "-ar", 48000, "-ac", 2, dst])
    return d


def monter(ident):
    s, e, c = histoire.scenario(ident), etat.rafraichir(etat.charger(ident)), config()
    manque = etat.resume(e)["clips_manquants"]
    if manque:
        raise ErreurStudio(f"Il manque les scènes {manque}")
    final = dossier("videos_finales") / f"{ident}.mp4"
    with tempfile.TemporaryDirectory(prefix="studio-") as t:
        t = Path(t)
        with ThreadPoolExecutor(3) as ex:
            durees = list(ex.map(lambda x: _clip(donnees() / e["scenes"][str(x[0])]["clip"], x[1], t / f"{x[0]:02d}.mov", t),
                                 enumerate(s["scenes"], 1)))
        total = sum(durees)
        (t / "liste.txt").write_text("".join(f"file '{i:02d}.mov'\n" for i in range(1, len(durees) + 1)), encoding="utf-8")
        entrees, fa, pistes = ["-f", "concat", "-safe", "0", "-i", "liste.txt"], [], ["[0:a]"]
        k = 1
        # effets : {"fichier", "scene", "a" (s dans la scène), "volume"}
        for fx in s.get("effets", []):
            src = dossier("effets") / fx["fichier"]
            sonder(src)
            pos = int(1000 * (sum(durees[:fx["scene"] - 1]) + fx.get("a", 0)))
            entrees += ["-i", str(src.resolve())]
            fa.append(f"[{k}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={fx.get('volume', 0.5)},"
                      f"adelay={pos}|{pos}[x{k}]")
            pistes.append(f"[x{k}]")
            k += 1
        plan = None
        if s.get("musique"):
            plan = plan_musique(s["musique"], total)
            noms = []
            for n in plan["fichiers"]:
                entrees += ["-i", str((dossier("musiques") / n).resolve())]
                fa.append(f"[{k}:a]aformat=sample_rates=48000:channel_layouts=stereo[mus{k}]")
                noms.append(f"[mus{k}]")
                k += 1
            if len(noms) == 2:
                fa.append(f"{''.join(noms)}acrossfade=d={plan['croise']}[mc]")
                noms = ["[mc]"]
            f = c["musique"]["fondu_fin_s"]
            fa.append(f"{noms[0]}atrim=0:{total:.5f},asetpts=PTS-STARTPTS,volume={plan['volume']},"
                      f"afade=t=out:st={max(0, total - f):.3f}:d={f},asplit=2[m][mesure]")
            pistes.append("[m]")
        fa.append(f"{''.join(pistes)}amix=inputs={len(pistes)}:normalize=0:duration=first,"
                  "alimiter=limit=0.84:level=false,aresample=48000[a]")
        # textes : petit titre au début, question à la fin, pas de sous-titres de dialogue
        shutil.copy(RACINE / "assets" / "Poppins-Bold.ttf", t / "police.ttf")
        vf, tx = [], c["textes"]
        for nom, texte, de, a, taille in (
                ("titre", s.get("texte_titre", s["titre"]), 0, tx["titre_s"], 58),
                ("question", s["question_finale"], total - tx["question_s"], total + 1, 60)):
            for j, ligne in enumerate(_texte(texte).split("\n")):
                (t / f"{nom}{j}.txt").write_text(ligne, encoding="utf-8", newline="")
                vf.append(f"drawtext=fontfile=police.ttf:textfile={nom}{j}.txt:expansion=none:fontsize={taille}:"
                          f"fontcolor=white:borderw=5:bordercolor=black@0.85:x=(w-text_w)/2:y={250 + j * 78}:"
                          f"enable='between(t,{de:.2f},{a:.2f})'")
        graphe = f"[0:v]{','.join(vf)}[v];" + ";".join(fa)
        sorties = ["-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "fast", "-crf", 18, "-pix_fmt", "yuv420p",
                   "-c:a", "aac", "-b:a", "192k", "-ar", 48000, "-movflags", "+faststart", "-t", f"{total:.5f}", "final.mp4"]
        if plan:
            sorties += ["-map", "[mesure]", "-c:a", "pcm_s16le", "musique.wav"]
        executer(["ffmpeg", "-v", "error", "-y", *entrees, "-filter_complex", graphe, *sorties], cwd=t)
        mesures = {"duree_prevue": round(total, 3), "durees": durees, "musique": plan}
        executer(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "liste.txt", "-vn", "voix_tout.wav"], cwd=t)
        mesures["voix_lufs"] = sonie(t / "voix_tout.wav")[0]
        if plan:
            mesures["musique_lufs"] = sonie(t / "musique.wav")[0]
        part = final.with_suffix(".part.mp4")
        shutil.copy2(t / "final.mp4", part)
        part.replace(final)
    executer(["ffmpeg", "-v", "error", "-y", "-i", final, "-vf", f"fps={20 / total:.5f},scale=216:-1,tile=10x2",
              "-frames:v", 1, final.with_suffix(".planche.jpg")])
    etat.invalider_apres(e, "montage")
    e["etapes"]["montage"] = True
    e["final"], e["montage"] = final.relative_to(donnees()).as_posix(), mesures
    e.pop("controle", None)
    etat.sauver(e)
    journal("montage", f"terminé, {total:.1f} s, musique {plan and plan['volume']}", ident)
    return final, mesures

"""Met à jour ce qu'ARENA AI sait des Brawlers : python importer.py [--hors-ligne]

Les chiffres viennent des tables du jeu republiées par l'API publique de Brawlify. Ce n'est pas une source de Supercell :
chaque chiffre est donc comparé à une seconde source (data/brawlstars/brawlers.json) et noté « confirmé » ou « en désaccord ».
Les textes téléchargés restent dans sources/, hors de GitHub ; seuls des nombres, des noms et des étiquettes sont gardés.
"""
import datetime
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ICI = Path(__file__).parent
API = "https://api.brawlapi.com/"
TABLES = dict(brawlers="v1/brawlers", characters="game/csv_logic/characters", skills="game/csv_logic/skills", cards="game/csv_logic/cards",
              projectiles="game/csv_logic/projectiles_logic", fr="game/localization/fr")
HORS_JEU = {"Buzz Lightyear"}         # invité d'une collaboration, retiré du jeu
CASE = 300                           # unités du jeu dans une case

# Une étiquette par mécanique : ce que la description officielle française dit, mot pour mot.
MECANIQUES = {
    "ralentit": r"ralenti", "étourdit": r"étourdi|assomm|paralys|immobilis|\bgel(e|é)?\b|gèle|congel|envoyant en l'air|projette (l|un|en) ",
    "repousse": r"repouss|projet\w+ .{0,30}(derrière|en arrière|au loin)|fait reculer|soufflés au loin|bouscul", "attire": r"attir|agripp|attrape|ramen(é|er)|ramène|charme",
    "soigne": r"soign|soins?\b|guéri|régénèr|régénér|(restaur|récup|rend|gagne|redonn)\w* .{0,45}(\bpv\b|points de vie|santé|vie\b)|santé est restaurée",
    "protège": r"bouclier|(réduit|réduire|réduisant|réduits?) .{0,35}dégâts|dégâts .{0,12}en moins|se protéger|immunis|invulnérab|pv supplémentaires|santé max\w* .{0,40}augment",
    "bloque les tirs": r"(bloque|détruit|arrête|absorbe)\w* .{0,25}(projectile|tir|attaque)|sacs de sable", "invisible": r"invisib|camoufl|se cacher", "révèle": r"révèl|repèr|voir (les ennemis|dans les buissons)",
    "accélère": r"vitesse (de déplacement|d'el|de d|du? )|plus vite|accélèr|sprint|\bvitesse .{0,30}augment|augmente\w* .{0,30}\bvitesse (de|d')", "saute": r"\bsaut|\bbondi|\bbond\b|s'envole|plonge|dans les airs|survole|atterrissage",
    "fonce": r"\bfonce|charge vers|se ru|\bruée?\b|dash|se précipite|s'élance|valse folle|entraîne vers", "téléporte": r"téléport",
    "casse les murs": r"(détrui|bris|pulvéris|abat|démoli)\w* .{0,40}(obstacle|mur|abri|décor|couvert)|obstacles? .{0,20}détrui",
    "bâtit un obstacle": r"haie|sacs de sable|fait (pousser|apparaître) .{0,25}(mur|obstacle)|crée un mur", "fait pousser des buissons": r"pousser des buissons",
    "invoque": r"invoqu|tourelle|canon de|convoqu|appelle .{0,25}(ours|chauve|robot|renfort)|robo-|clone|ombre apparaît|ombres|double de|larve|\bego\b|totem|installe une base|installe",
    "perce": r"transperc|passe à travers|traversent? (les|ses) (ennemis|cibles|adversaires)", "rebondit": r"ricoch|rebond", "par-dessus les murs": r"par-dessus|au-dessus des (murs|obstacles)|survole les obstacles",
    "recharge les munitions": r"recharg\w+ .{0,40}munition|munitions? .{0,30}recharg|(temps pour|délai de) recharg|recharge .{0,25}plus (rapide|vite)|roquette, augmentant",
    "charge le Super": r"(charg|recharg)\w* .{0,30}\bsuper\b|\bsuper\b .{0,30}(charg|recharg)", "frappe plus fort": r"dégâts supplémentaires|(augment|amélior)\w* .{0,40}dégâts|dégâts .{0,45}augment|\+_+",
    "porte plus loin": r"portée .{0,40}(augment|plus grande|supérieure|accrue)|augment\w* .{0,25}portée|(distance|portée) .{0,30}plus (loin|grande)|prolong|zone .{0,30}augment|plus larges?",
    "dégâts dans la durée": r"poison|empoisonn|brûl|\bfeu\b|enflamm|dégâts .{0,20}(continu|sur la durée|par seconde)", "empêche de soigner": r"(rédui|empêch|diminu)\w* .{0,40}(soin|guérison)",
    "fait taire": r"empêch\w* .{0,40}(attaquer|utiliser)|rédui\w+ au silence|incapables? d", "affaiblit": r"(adversaires|ennemis) perdent|réduit les munitions|inflige\w* .{0,15}moins de dégâts aux", "piège": r"piège|\bmines?\b",
    "vise tout seul": r"se dirige\w* droit|tête chercheuse|suit les ennemis|suivent les ennemis", "zone au sol": r"\bzone\b|flaque|nuage|tempête|au sol|large surface",
}


def telecharger(hors_ligne=False):
    dossier = ICI / "sources"
    dossier.mkdir(exist_ok=True)

    def une(nom):
        f = dossier / f"{nom}.json"
        if not hors_ligne:
            q = urllib.request.Request(API + TABLES[nom], headers={"User-Agent": "Mozilla/5.0 (outil personnel)"})
            with urllib.request.urlopen(q, timeout=60) as r:
                octets = r.read()
            json.loads(octets)              # un fichier coupé ne remplace pas le bon
            f.write_bytes(octets)
        return nom, json.loads(f.read_text(encoding="utf-8"))
    with ThreadPoolExecutor(4) as e:
        return dict(e.map(une, TABLES))


def simple(nom):
    return re.sub(r"[^A-Z0-9]", "", nom.upper())


def mecaniques(texte):
    texte = re.sub(r"<[^>]*>", "_", texte).replace("\xa0", " ").lower()
    return [m for m, motif in MECANIQUES.items() if re.search(motif, texte)]


def accord(ici, ailleurs, tolerance=.02):
    if ailleurs is None or ici is None:
        return "une seule source"
    return "confirmé" if abs(ici - ailleurs) <= tolerance * max(1, abs(ailleurs)) else "en désaccord"


def lire_degats(texte):
    """« 5 × 340 » : (5, 340) ; « 1700 » : (1, 1700)."""
    n = [int(x) for x in re.findall(r"\d+", texte or "")]
    return (n[0], n[1]) if len(n) == 2 else (1, n[0]) if len(n) == 1 else (None, None)


def construire(t, autre):
    texte = lambda tid: (t["fr"].get(tid) or {}).get("FR", "")
    heros = {v["id"]: v for v in t["characters"].values() if v.get("Type") == "Hero" and not v.get("Disabled")}
    cartes = {}
    for v in t["cards"].values():
        if not v.get("Disabled") and not v.get("LockedForChronos") and v.get("MetaType") in (2, 3, 4, 5, 6):
            cartes.setdefault(v["Target"], {}).setdefault(v["MetaType"], []).append(v)
    ailleurs = {simple(b["name"]): b for b in autre["brawlers"]}
    out = []
    for b in sorted(t["brawlers"]["list"], key=lambda b: b["name"].upper()):
        h = heros.get(b["id"])
        if h is None or not b["released"] or b["name"] in HORS_JEU:
            continue
        a = ailleurs.get(simple(b["name"]), {})
        w, u = t["skills"][h["WeaponSkill"]], t["skills"][h["UltimateSkill"]]
        tir = lambda q: t["projectiles"].get((q.get("Projectiles") or "").split(";")[0], {})
        p, pu = tir(w), tir(u)
        k = cartes.get(h["Name"], {})

        def capacite(c):
            d = texte(c["TID"] + "_DESC")
            return dict(nom=texte(c["TID"]).capitalize(), mecaniques=mecaniques(d))
        nombre, ailleurs_d = lire_degats(a.get("damage"))
        portee = round(w["CastingRange"] / 3, 2) if w.get("CastingRange") else None
        proche, loin = p.get("DamagePercentStart") or 100, p.get("DamagePercentEnd") or 100
        premier = lambda n: capacite(k[n][0]) if k.get(n) else dict(nom="", mecaniques=[])
        attaque, ulti = premier(2), premier(3)
        for x, q in ((attaque, p), (ulti, pu)):
            for nom, vrai in (("par-dessus les murs", q.get("Indirect")), ("perce", q.get("PiercesCharacters")), ("rebondit", q.get("IsBouncing"))):
                if vrai and nom not in x["mecaniques"]:
                    x["mecaniques"].append(nom)
        fiche = dict(
            nom=b["name"], nom_fr=texte(h["TID"]).title(), classe=a.get("class"), vie=h["Hitpoints"], vitesse=round(h["Speed"] / CASE, 2),
            attaque=dict(attaque, portee=portee, degats=w.get("Damage") or None, fois=nombre, recharge=(w.get("RechargeTime") or 0) / 1000 or None,
                         munitions=w.get("MaxCharge") or None, eventail=w.get("Spread") or 0,
                         vitesse_du_tir=round(p["Speed"] / CASE, 1) if p.get("Speed") else None,
                         gerbe=(w.get("NumBulletsInOneAttack") or 0) >= 3 and (w.get("Spread") or 0) >= 20 and not p.get("DamageOnlyWithOneProj"),
                         degats_selon_distance=[proche, loin] if proche != loin else None),
            super=dict(ulti, portee=round(u["CastingRange"] / 3, 2) if u.get("CastingRange") else None, degats=u.get("Damage") or None),
            gadgets=[capacite(c) for c in k.get(5, [])], pouvoirs_star=[capacite(c) for c in k.get(4, [])],
            hypercharge=capacite(k[6][0]) if k.get(6) else None,
            verification=dict(vie=accord(h["Hitpoints"], a.get("hp")), vitesse=accord(h["Speed"], a.get("speed")), portee=accord(portee, a.get("range")),
                              degats=accord(w.get("Damage") or None, ailleurs_d)))
        fiche["autre_source"] = {c: v for c, v in dict(vie=a.get("hp"), vitesse=a.get("speed") and round(a["speed"] / CASE, 2), portee=a.get("range"),
                                                       degats=a.get("damage")).items() if fiche["verification"][c] == "en désaccord"}
        out.append(fiche)
    connus = {simple(f["nom"]) for f in out}
    return dict(note="Contenu non officiel, ni approuvé ni sponsorisé par Supercell. Vie et dégâts au niveau 1, distances en cases.",
                source=API, releve=datetime.date.today().isoformat(), brawlers=out,
                sans_donnees=sorted(b["name"] for b in autre["brawlers"] if simple(b["name"]) not in connus))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    autre = json.loads((ICI.parent / "data/brawlstars/brawlers.json").read_text(encoding="utf-8"))
    r = construire(telecharger("--hors-ligne" in sys.argv), autre)
    f = ICI / "brawlers.json"
    avant = {b["nom"]: b for b in json.loads(f.read_text(encoding="utf-8"))["brawlers"]} if f.exists() else {}
    f.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    for b in r["brawlers"]:
        if b["nom"] not in avant and avant:
            print("nouveau :", b["nom"])
        elif avant and b != avant[b["nom"]]:
            print("changé :", b["nom"])
    n = lambda c, v: sum(b["verification"][c] == v for b in r["brawlers"])
    print(f"{len(r['brawlers'])} Brawlers ; sans données : {', '.join(r['sans_donnees']) or 'aucun'}")
    for c in ("vie", "vitesse", "portee", "degats"):
        print(f"  {c} : {n(c, 'confirmé')} confirmés par deux sources, {n(c, 'en désaccord')} en désaccord, {n(c, 'une seule source')} avec une seule source")

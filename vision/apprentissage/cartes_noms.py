"""Fabrique `cartes_noms.json` : nom, mode et statut des cartes, d'après l'API publique de Brawlify.

    curl -o maps.json https://api.brawlapi.com/v1/maps
    python vision/apprentissage/cartes_noms.py maps.json

L'API dit si une carte est désactivée, mais plus laquelle est dans la rotation du jour.
Le caractère permanent ou d'événement d'un mode est un classement fait ici, l'API ne le donne pas.
"""
import json
import sys
from pathlib import Path

FRANCAIS = {"Gem Grab": "Razzia de gemmes", "Heist": "Braquage", "Bounty": "Prime", "Hot Zone": "Zone réservée", "Knockout": "Hors-jeu",
            "Solo Showdown": "Survivant solo", "Duo Showdown": "Survivant duo", "Trio Showdown": "Survivant trio"}
HABITUELS = {*FRANCAIS, "Brawl Ball", "Duels", "Wipeout", "Knockout 5v5", "Brawl Ball 5v5", "Gem Grab 5v5", "Wipeout 5v5", "Brawl Hockey"}

if __name__ == "__main__":
    out = {}
    for m in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["list"]:
        mode = m["gameMode"]["name"]
        out[str(m["id"] - 15000000)] = dict(nom=m["name"].strip(), mode=FRANCAIS.get(mode, mode),
                                            statut="ancienne (désactivée)" if m["disabled"] else
                                            "en service" if mode in HABITUELS else "en service, mode d'événement")
    f = Path(__file__).parent.parent / "cartes_noms.json"
    f.write_text("{\n" + ",\n".join(f'"{k}":{json.dumps(v, ensure_ascii=False)}' for k, v in sorted(out.items(), key=lambda c: int(c[0]))) + "\n}\n", encoding="utf-8")
    print(len(out), "cartes ->", f)

"""Importe vie, vitesse et portée des Brawlers depuis un tableau Markdown, en écartant les valeurs incohérentes.
Usage : python3 tools/import-stats.py tableau.md"""
import json, re, sys

SRC = "https://www.noff.gg/brawl-stars/brawlers"
# Portées admises pour chaque étiquette, en cases. Hors de ces bornes, la ligne se contredit : portée inconnue.
SPAN = {"Short": (1.3, 4.0), "Normal": (4.0, 7.0), "Long": (6.6, 9.1), "Very Long": (9.2, 12.0)}
SPEED = {"Very Slow": 600, "Slow": 675, "Normal": 750, "Fast": 800, "Very Fast": 855}
# Lus directement sur la page du Brawler (wiki Fandom, 27/12/2026) : prioritaires.
WIKI = {"Piper": {"hp": 2800}, "Crow": {"hp": 2800}, "Surge": {"speed": 705}, "Sam": {"range": 3.0, "speed": 800}}

path = "data/brawlstars/brawlers.json"
data = json.load(open(path))
rows = {}
for line in open(sys.argv[1]):
    m = re.match(r"\|([^|]+)\|(\d{4})\|([^|]+)\|([^|]+)\|([^|]*)\((.*)\)\|", line.strip())
    if m:
        rows[m[1].strip()] = m
missing = [b["name"] for b in data["brawlers"] if b["name"] not in rows]
unknown = []
for b in data["brawlers"]:
    m = rows.get(b["name"])
    if not m:
        continue
    b.update(hp=int(m[2]), damage=m[3].replace(" x ", " × "), speed=SPEED[m[4].strip()], stats_source=SRC)
    b.pop("range", None)
    old = b.pop("stats", None)
    if old:
        b.update({k: old[k] for k in ("reload", "attack", "super", "gadgets", "star")})
    try:
        r = round(float(m[6]) / 3, 2)
        lo, hi = SPAN[m[5].strip()]
        if lo <= r <= hi:
            b["range"] = r
    except (ValueError, KeyError):
        pass
    if b["name"] in WIKI:
        b.update(WIKI[b["name"]], stats_source="https://brawlstars.fandom.com/wiki/" + b["name"])
    if "range" not in b:
        unknown.append(b["name"])
data["stats_checked"] = "2026-12-27"
data["stats_note"] = "Vie et dégâts au niveau 1. Portée en cases. Site non officiel, recoupé avec le wiki sur quelques Brawlers seulement."
json.dump(data, open(path, "w"), ensure_ascii=False, indent=1)
print(len(rows), "lignes ;", "absents du tableau :", missing, "; portée inconnue :", unknown)

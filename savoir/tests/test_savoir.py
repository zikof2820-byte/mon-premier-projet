"""python -m pytest savoir/tests : cohérence des fiches, sans connexion."""
import json
import sys
from pathlib import Path

import pytest

SAVOIR = Path(__file__).parent.parent
sys.path.insert(0, str(SAVOIR))
import fiches
import importer

BASE, PLANS, SANS = fiches.tout()


def test_chaque_brawler_a_ses_capacites():
    connus = json.loads((SAVOIR.parent / "data/brawlstars/brawlers.json").read_text(encoding="utf-8"))["brawlers"]
    assert len(BASE) + len(SANS) == len(connus)
    for b in BASE.values():
        assert len(b["gadgets"]) == 2 and len(b["pouvoirs_star"]) == 2 and b["attaque"]["nom"] and b["super"]["nom"], b["nom"]
        assert 1500 < b["vie"] < 12000 and 1 < b["vitesse"] < 5 and b["classe"] in fiches.CLASSES, b["nom"]


def test_on_retrouve_un_brawler_par_son_nom_francais():
    assert fiches.trouver("polly")["nom"] == "Piper" and fiches.trouver("el primo")["nom"] == "El Primo" and fiches.trouver("personne") is None


def test_les_distances_suivent_la_mecanique():
    piper, primo, barley = (fiches.trouver(n) for n in ("Piper", "El Primo", "Barley"))
    assert fiches.distance(piper)[0] > 8 and fiches.distance(primo)[0] == 0 and "murs" in fiches.distance(barley)[2]


def test_un_duel_se_calcule_dans_les_deux_sens():
    texte = "\n".join(fiches.duel(fiches.trouver("Piper"), fiches.trouver("El Primo")))
    assert "Piper élimine El Primo en 4 attaques" in texte and "au contact" in texte and "Super de El Primo" in texte


def test_des_degats_contradictoires_ne_servent_pas_a_calculer():
    b = json.loads(json.dumps(fiches.trouver("Piper")))
    b["autre_source"]["degats"] = "900"
    assert fiches.degats_pleins(b) is None and fiches.duree(b, b) is None


def test_personne_n_est_dit_maitrise_sans_preuve():
    assert max(fiches.niveau(b) for b in BASE.values()) <= 3
    assert all(fiches.niveau(b) < 3 for b in BASE.values() if b["nom"] not in PLANS)


def test_les_plans_sont_complets_et_pour_de_vrais_brawlers():
    for nom, p in PLANS.items():
        assert nom in BASE and set(p) == {"role", "placement", "attaque", "super", "capacites", "eviter"} and all(p.values()), nom


def test_le_tableau_est_a_jour():
    assert (SAVOIR / "MAITRISE.md").read_text(encoding="utf-8") == fiches.tableau()


@pytest.mark.parametrize("texte, attendu", [
    ("Belle rebondit contre les murs", ["rebondit"]), ("Il gagne <c>10</c> PV par attaque", ["soigne"]),
    ("La tourelle ralentit les ennemis", ["ralentit", "invoque"]), ("Rien de spécial", [])])
def test_mecaniques_lues_dans_une_description(texte, attendu):
    assert importer.mecaniques(texte) == attendu

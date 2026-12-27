"""Images fabriquées ici, jamais tirées d'une vraie partie : python3 -m pytest vision/tests"""
import json
import re
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import interface
from detecter import detecter, largeur_barre
from extraire import redresser, zone_de_jeu
from mesurer import comparer, comparer_tirs, intervalle
from rapport import masquer_pseudos
from suivre import Camera, combler, lisser_cubes, lisser_vie, vers_ecran, vers_sol
from tirs import attaques_du_joueur, droit, relier

VISION = Path(__file__).parent.parent
HERBE, VERT, ROUGE, ORANGE, NOIR = (24, 78, 62), (60, 225, 70), (60, 40, 235), (40, 120, 250), (45, 25, 25)     # bleu, vert, rouge


def ecrire(image, texte, cx, cy, corps):
    im = Image.fromarray(image)
    police = ImageFont.truetype(str(VISION / "police/LilitaOne-Regular.ttf"), corps)
    ImageDraw.Draw(im).text((cx, cy), texte, font=police, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0), anchor="mm")
    return np.array(im)


def scene(unites):
    """Décor uni et barres de vie comme dans le jeu : (moi ?, centre x, haut y, vie, part pleine, munitions)."""
    image = np.full((592, 1280, 3), HERBE, np.uint8)
    for moi, x, y, vie, part, balles in unites:
        l = largeur_barre(y, moi)
        g, d = int(x - l / 2), int(x + l / 2)
        image[y - 1:y + (17 if moi else 8), g - 2:d + 2] = NOIR
        image[y:y + 7, g:int(g + l * part)] = VERT if moi else ROUGE
        if moi:
            for k in range(balles):
                image[y + 10:y + 14, int(g + k * l / 3) + 1:int(g + (k + 1) * l / 3) - 1] = ORANGE
        image = ecrire(image, str(vie), x, y - 5, 12)
    return image


def test_trouve_le_joueur_et_l_ennemi_avec_leur_vie():
    trouves = detecter(scene([(True, 640, 240, 4300, 1, 2), (False, 860, 320, 2678, .6, 0)]), (114, 1167))
    par_type = {u.type: u for u in trouves}
    assert len(trouves) == 2 and "moi" in par_type
    autre = next(u for u in trouves if u.type != "moi")
    assert par_type["moi"].vie == 4300 and autre.vie == 2678
    assert abs(par_type["moi"].x - 640) < 4 and abs(autre.x - 860) < 4


def test_ne_voit_rien_sur_un_decor_vide():
    assert detecter(scene([]), (114, 1167)) == []


def test_compte_les_munitions():
    for n in range(4):
        assert interface.munitions(scene([(True, 640, 240, 4300, 1, n)]), 640, 240) == n


def test_super_pret_en_charge_ou_masque():
    image = scene([])
    assert interface.super_pret(image) is None
    cv2.circle(image, (905, 430), 40, (30, 160, 250), -1)
    assert interface.super_pret(image) is True
    cv2.circle(image, (905, 430), 40, (150, 90, 40), -1)
    assert interface.super_pret(image) is False


def test_sol_et_ecran_sont_inverses():
    for x, y in ((200, 80), (640, 296), (1100, 560)):
        assert np.allclose(vers_ecran(*vers_sol(x, y)), (x, y))


def test_la_camera_mesure_le_deplacement_du_decor():
    alea = np.random.default_rng(1)
    decor = cv2.GaussianBlur(alea.integers(0, 255, (700, 1400, 3), np.uint8), (9, 9), 0)
    camera = Camera((0, 1280))
    # à plat, sans perspective, seul le sens et l'ordre de grandeur sont vérifiés
    camera.suivre(decor[50:642, 50:1330])
    pos = camera.suivre(decor[50:642, 58:1338])
    assert .15 < pos[0] < .24 and abs(pos[1]) < .02


def vus(valeurs, **reste):
    return {n: dict(vie=v, part=None, sur=.9, cubes=v, **reste) for n, v in enumerate(valeurs)}


def test_une_lecture_fausse_isolee_est_ecartee():
    assert list(lisser_vie(vus([4300] * 10 + [9300] + [4300] * 10)).values()) == [4300] * 21


def test_un_vrai_changement_de_vie_est_garde_au_bon_moment():
    s = lisser_vie(vus([4300] * 10 + [2430] * 10))
    assert s[9] == 4300 and s[10] == 2430


def test_les_cubes_ne_diminuent_jamais():
    s = list(lisser_cubes(vus([1] * 8 + [2] * 8 + [None] * 3 + [2] * 5)).values())
    assert s == sorted(s) and s[0] == 1 and s[-1] == 2


def test_un_trou_court_est_estime_et_signale():
    m = lambda x: dict(pos=(x, 0.), barre=(x, 0.), pieds=(x, 0.), vie=100, mode="vu")
    r = combler({0: m(0.), 4: m(4.), 40: m(9.)})
    assert r[2]["pos"][0] == 2 and r[2]["mode"] == "estime" and 20 not in r


def test_relie_un_projectile_mais_pas_un_marcheur():
    def suite(vitesse):
        out, cams = {}, {}
        for n in range(0, 24, 2):
            x, y = vers_ecran(-4 + vitesse * n / 60, vers_sol(640, 296)[1])
            out[n], cams[n] = [(float(x), float(y), 80, "moi")], np.zeros(2)
        return [t for t in relier(out, cams, 60) if droit(t)]
    assert len(suite(9)) == 1 and suite(2.5) == []


def partie(munitions, super_=None):
    return dict(cadence=60, unites=[dict(type="moi", vus=[dict(image=2 * k, munitions=m) for k, m in enumerate(munitions)])],
                etat=[dict(image=2 * k, super=s) for k, s in enumerate(super_ or [False] * len(munitions))])


def test_une_munition_de_moins_est_un_tir_un_clignotement_non():
    assert [a["image"] for a in attaques_du_joueur(partie([3] * 30 + [2] * 60))] == [60]
    assert attaques_du_joueur(partie([3] * 30 + [2] * 8 + [3] * 30)) == []


def test_le_super_qui_s_eteint_est_une_attaque():
    r = attaques_du_joueur(partie([3] * 80, [True] * 40 + [False] * 40))
    assert [(a["sorte"], a["image"]) for a in r] == [("super", 80)]


def test_la_mesure_compte_les_rates_et_les_inventions():
    verite = dict(images={"0": dict(restants=5, munitions=None, super=None, unites=[["ennemi", 500, 200, 500, 260, 1000, 1], ["caisse", 900, 300, 900, 350, 4500, 0]])})
    analyse = dict(etat=[dict(image=0, restants=5, super=None)], unites=[
        dict(type="ennemi", vus=[dict(image=0, barre=[500, 196], pieds=[500, 260], vie=1000, cubes=1)]),
        dict(type="ennemi", vus=[dict(image=0, barre=[200, 400], pieds=[200, 460], vie=50, cubes=0)])])
    r = comparer(analyse, verite)
    assert r["ennemi"] == dict(attendus=1, trouves=1) and r["caisse"] == dict(attendus=1, trouves=0)
    assert r["en_trop"] == 1 and r["vie"] == dict(justes=1, sur=2)
    a, b = intervalle(20, 20)
    assert a < .85 and b > .99


def test_un_tir_du_mauvais_camp_compte_comme_faux():
    verite = dict(passages=[[0, 100]], attaques=[["moi", "tir", 10, [10, 30], [500, 300]]])
    tir = dict(debut=12, fin=28, camp="ennemi", trajet=[[12, 500, 300, 0, 0]])
    assert comparer_tirs([tir], [], verite)["vols"] == (0, 1)
    assert comparer_tirs([tir], [], verite)["faux"] == [(12, "ennemi")]
    assert comparer_tirs([tir | dict(camp="moi")], [], verite)["vols"] == (1, 1)


def test_le_rapport_brouille_le_pseudo_mais_garde_la_vie():
    avant = ecrire(scene([(False, 700, 300, 2678, 1, 0)]), "PSEUDO TEST", 700, 277, 15)
    apres = avant.copy()
    masquer_pseudos(apres, (114, 1167), [(700, 300)])
    nom, vie = (slice(270, 285), slice(640, 760)), (slice(289, 310), slice(660, 740))
    assert apres[nom].std(axis=0).max() < 1 and (apres[vie] == avant[vie]).all()


def test_redresse_une_video_filmee_debout_et_trouve_les_bords():
    assert redresser(np.zeros((1280, 592, 3), np.uint8)).shape == (592, 1280, 3)
    vue = scene([])
    vue[:, :114] = vue[:, 1167:] = 0
    assert zone_de_jeu([vue, vue]) == (114, 1167)


def test_aucun_texte_libre_dans_la_verite_terrain():
    """Les annotations vont sur GitHub : elles ne doivent contenir ni pseudo ni image."""
    permis = {"moi", "ennemi", "caisse", "bord", "tir", "super"}

    def mots(x):
        if isinstance(x, str):
            yield x
        elif isinstance(x, (list, dict)):
            for v in (x.values() if isinstance(x, dict) else x):
                yield from mots(v)
    for f in (VISION / "verite").glob("*.json"):
        d = json.loads(f.read_text())
        assert set(mots([d.get("images"), d.get("attaques")])) <= permis, f.name
    assert not [f for f in VISION.rglob("*") if re.search(r"\.(png|jpe?g|mp4|mov)$", f.name, re.I) and "sorties" not in f.parts]

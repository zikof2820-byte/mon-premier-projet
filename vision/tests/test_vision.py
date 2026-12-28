"""Images fabriquées ici, jamais tirées d'une vraie partie : python3 -m pytest vision/tests"""
import json
import re
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

import analyser
import cartes
import catalogue
import extraire
import interface
import machine
import rapport
import score
import terrain
from detecter import detecter, largeur_barre
from extraire import normaliser, redresser, zone_de_jeu
from partie import bilan, decor
import tirs
from mesurer import comparer, comparer_coups, comparer_score, comparer_terrain, comparer_tirs, intervalle
from rapport import masquer_pseudos
from suivre import Camera, combler, lisser_cubes, lisser_vie, vers_ecran, vers_sol
from tirs import attaques_du_joueur, coups_recus, droit, relier, taches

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
    permis = {"moi", "allie", "ennemi", "caisse", "bord", "tir", "super", "nous", "eux"}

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


# --- Lot 2 : tirs ennemis, coups reçus, autres formats, petit PC -----------------

def test_ma_barre_est_reconnue_verte_jaune_ou_rouge():
    """Blessé, ma barre jaunit puis clignote en rouge : seul mon nom reste vert."""
    for couleur in (VERT, (40, 215, 250), ROUGE):
        image = scene([(True, 640, 240, 4300, .3, 2)])
        l = largeur_barre(240, True)
        image[240:247, int(640 - l / 2):int(640 - l / 2 + l * .3)] = couleur
        image[219:228, 612:668] = VERT
        assert [u.type for u in detecter(image, (114, 1167)) if u.type == "moi"] == ["moi"], couleur


def test_lit_des_nombres_de_deux_a_cinq_chiffres():
    for vie in (87, 640, 3900, 4282, 6473, 12800):
        image = scene([(False, 700, 300, vie, .7, 0)])
        assert interface.lire_vie(image, 700, 300)[0] == vie


def projectile(x, coeur, halo):
    image = np.full((592, 1280, 3), HERBE, np.uint8)
    cv2.circle(image, (x, 420), 15, halo, -1)
    if coeur:
        cv2.circle(image, (x, 420), 9, (255, 255, 255), -1)
    return image


def voir(vues):
    return taches(*vues, [np.zeros(2)] * 3, (114, 1167), [])


def test_projectile_ennemi_a_coeur_blanc_et_halo_rose():
    trouves = voir([projectile(x, True, (140, 90, 250)) for x in (540, 580, 620)])
    assert [t[3] for t in trouves] == ["ennemi"] and abs(trouves[0][0] - 580) < 6


def test_un_objet_blanc_seul_n_est_pas_un_tir():
    assert voir([projectile(x, True, (250, 250, 250)) for x in (540, 580, 620)]) == []


def test_un_bouton_immobile_a_l_ecran_n_est_pas_un_tir():
    vues = [projectile(580, True, (140, 90, 250)) for _ in range(3)]
    # la caméra avance d'une demi-case par image, mais le bouton reste au même endroit de l'écran
    assert taches(*vues, [np.array([k / 2, 0.]) for k in range(3)], (114, 1167), []) == []


def partie_fictive(vies):
    vus = [dict(image=n, x=0, y=0, vie=v, cubes=0, munitions=3, part=v / 4500) for n, v in enumerate(vies)]
    return dict(cadence=30, pas=1, unites=[dict(id=1, type="moi", brawler="Shelly", vus=vus)], attaques=[], coups=[],
                etat=[dict(image=n, t=n / 30, restants=5) for n in range(len(vies))])


def test_une_baisse_de_vie_est_un_coup_une_erreur_de_lecture_non():
    vies = [4300] * 40 + [4100] * 40 + [700] * 3 + [4100] * 40 + [4500] * 40
    tir = dict(camp="ennemi", debut=30, fin=38)
    assert coups_recus(partie_fictive(vies), [tir]) == [dict(image=40, perte=200, tir=0)]


def test_le_bilan_dit_quand_il_ne_sait_pas():
    p = partie_fictive([4300] * 30)
    assert "Shelly" in bilan(p) and "Coups reçus : 0" in bilan(p)
    p["unites"] = []
    assert "pas trouvé" in bilan(p)


def test_le_nombre_de_lecteurs_suit_la_memoire_libre():
    assert machine.equipiers(4, 8000) == 4
    assert machine.equipiers(4, 1200) == 2
    assert machine.equipiers(4, 100) == 1
    assert machine.memoire_libre() > 0


def test_une_video_rognee_retrouve_la_meme_echelle():
    vue = scene([(True, 640, 240, 4300, .8, 3)])
    petite = cv2.resize(vue, None, fx=.8, fy=.8, interpolation=cv2.INTER_AREA)
    grande = normaliser(petite, (False, 0, petite.shape[0], petite.shape[1] / 2))
    assert grande.shape == vue.shape and abs(detecter(grande, (0, 1280))[0].x - 640) < 4


def test_la_video_annotee_s_ecrit_aussi_sans_ffmpeg(tmp_path):
    v = rapport._Simple(tmp_path / "x.mp4", 320, 240, 30)
    for _ in range(5):
        v.ajouter(np.zeros((240, 320, 3), np.uint8))
    v.finir()
    assert int(cv2.VideoCapture(str(tmp_path / "x.mp4")).get(cv2.CAP_PROP_FRAME_COUNT)) == 5


def test_un_nombre_mal_lu_mais_une_barre_pleine_n_est_pas_un_coup():
    p = partie_fictive([4300] * 40 + [1300] * 60)
    for m in p["unites"][0]["vus"]:
        m["part"] = .95
    assert coups_recus(p) == []


def test_la_mesure_des_coups_compte_les_rates_et_les_inventions():
    assert comparer_coups([dict(image=105), dict(image=300)], [100, 200]) == (1, 2, [300])


def test_un_nombre_a_moitie_cache_n_est_pas_un_enorme_coup():
    # 10742 caché par le nombre d'un voisin se lit 142 puis 978 ; la vraie perte est 1824
    vies = [10742] * 20 + [142] * 5 + [978] * 4 + [8918] * 20
    vus = [dict(image=2 * n, vie=v, part=None) for n, v in enumerate(vies)]
    analyse = dict(cadence=60, unites=[dict(type="moi", vus=vus)])
    assert [(c["image"], c["perte"]) for c in tirs.coups_recus(analyse)] == [(40, 1824)]
    # deux vrais coups de suite restent deux coups
    vies = [5000] * 20 + [4000] * 10 + [2500] * 20
    vus = [dict(image=2 * n, vie=v, part=None) for n, v in enumerate(vies)]
    assert [c["perte"] for c in tirs.coups_recus(dict(cadence=60, unites=[dict(type="moi", vus=vus)]))] == [1000, 1500]


# --- murs, eau, buissons -------------------------------------------------------------------------

SOL, MUR, FACE, EAU = (120, 180, 210), (90, 70, 150), (45, 30, 70), (220, 150, 40)


def decor_vu(plan, camera, ici):
    """Ce que verrait la caméra d'un décor dessiné : un mur de 3 cases, une mare de 4 cases, autour de la case `ici`."""
    (x0, y0), n = plan.fenetre(camera)
    p = np.zeros((n[1] * terrain.PX, n[0] * terrain.PX, 3), np.uint8)
    p[:] = SOL
    def bloc(a, b, c, d, couleur):
        k = lambda v: max(0, round(v * terrain.PX))
        p[k(b + ici[1] - y0):k(d + ici[1] - y0), k(a + ici[0] - x0):k(c + ici[0] - x0)] = couleur
    bloc(2, 1, 5, 2, MUR); bloc(2, 2, 5, 2.72, FACE); bloc(-4, 1.72, 0, 3.72, EAU)
    coins = np.array([[0, 0], [n[0], 0], [0, n[1]], [n[0], n[1]]], np.float32)
    m = cv2.getPerspectiveTransform(coins * terrain.PX, plan.ecran(coins + [x0, y0], camera).astype(np.float32))
    return cv2.warpPerspective(p, m, (1280, 592))


def test_la_carte_se_recolle_malgre_la_camera_qui_bouge():
    plan = terrain.Plan((114, 1167), terrain.CASE)
    positions = np.array([[.31 * k, .17 * k] for k in range(12)])
    carte = terrain.Carte(plan, positions)
    ici = plan.cases((plan.bas + plan.haut) / 2).round().astype(int)
    for p in positions:
        carte.ajouter(decor_vu(plan, p, ici), p)
    vue = carte.vue()
    def en(x, y):
        j, i = (int((v - o) * terrain.PX) for v, o in ((y + ici[1], carte.origine[1]), (x + ici[0], carte.origine[0])))
        return vue[j, i].astype(int)
    for x, y, attendu in ((3.5, 1.5, MUR), (3.5, 2.3, FACE), (-2, 2.7, EAU), (1, 5, SOL)):
        assert np.abs(en(x, y) - attendu).max() < 25, (x, y, en(x, y))


def test_une_coupure_dans_la_video_recommence_la_carte():
    etat = [dict(image=n, points=0 if n == 20 else 100, camera=[0, 0]) for n in range(40)]
    assert len(terrain.scenes(etat)) == 2


def test_les_cases_semblables_votent_pour_la_case_hesitante():
    p = np.array([[.02, .94, .02, .02]] * 6 + [[.02, .45, .51, .02]] + [[.94, .02, .02, .02]] * 6)
    vus = np.array([[10., 0]] * 7 + [[200., 50]] * 6)
    assert terrain.voter(p, vus, voisines=5).argmax(axis=1).tolist() == [1] * 7 + [0] * 6


def scene_lue():
    return dict(debut=0, fin=100, origine=[-3, 2], case=[.987, .982], phase=[.4, .1], derive=[[0, 0, 0], [50, .1, -.05]],
                lignes=["..#", "~b?"])


def test_une_case_et_sa_place_sont_inverses():
    s = scene_lue()
    for image in (10, 70):
        assert terrain.case_de(s, *terrain.place_de(s, 2, 1, image), image) == (2, 1)


def test_une_case_jamais_vue_reste_inconnue():
    s = scene_lue()
    assert [terrain.terrain_en(s, *c) for c in ((2, 0), (2, 1), (9, 9), (-1, 0))] == ["#", "?", "?", "?"]


def test_le_bilan_donne_le_temps_passe_dans_un_buisson():
    s = scene_lue()
    x, y = terrain.place_de(s, 1, 1, 0)
    a, b = terrain.place_de(s, 0, 0, 0)
    moi = dict(vus=[dict(x=x, y=y, image=0)] + [dict(x=a, y=b, image=1)] * 3)
    assert "5 cases, dont 1 de mur, 1 d'eau et 1 de buisson" in decor(dict(terrain=[s]), moi)[0]
    assert "environ 25 %" in decor(dict(terrain=[s]), moi)[0]
    assert decor({}, moi) == ["Terrain : pas lu"]


def test_la_mesure_du_terrain_compte_les_confusions_et_ignore_le_doute():
    verite = dict(scenes=[dict(debut=0, fin=100, origine=[-3, 2], lignes=[".##", "~??"])])
    m = comparer_terrain([scene_lue()], verite)
    assert m.tolist() == [[1, 0, 0, 0], [1, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 0]]


def test_le_lecteur_de_terrain_reconnait_un_decor_dessine():
    """Un décor aux couleurs quelconques : le modèle livré doit distinguer sol, mur et eau."""
    n = terrain.FIN
    p = np.zeros((20 * n, 20 * n, 3), np.uint8)
    p[:] = SOL
    p[8 * n:10 * n, 4 * n:9 * n], p[10 * n:int(10.72 * n), 4 * n:9 * n] = MUR, FACE
    p[int(4.72 * n):int(8.72 * n), 12 * n:17 * n] = EAU
    lu = terrain.reconnaitre(p, np.ones(p.shape[:2], bool)).argmax(axis=0)
    assert (lu[8:10, 4:9] == 1).mean() > .8 and (lu[14:19] == 0).mean() > .9 and (lu[5:8, 13:16] == 2).mean() > .8


def test_une_video_sans_decor_reperable_ne_fait_pas_planter(tmp_path):
    f = tmp_path / "v.mp4"
    v = cv2.VideoWriter(str(f), cv2.VideoWriter_fourcc(*"mp4v"), 30, (1280, 592))
    for _ in range(12):
        v.write(np.full((592, 1280, 3), HERBE, np.uint8))
    v.release()
    etat = [dict(image=n, points=0, camera=[0, 0]) for n in range(12)]
    assert terrain.lire(str(f), dict(etat=etat, cadence=30, pas=1, zone=(114, 1167), unites=[])) == []


# --- Reconnaître la carte ---------------------------------------------------------

def vue_bruitee(plan, coin, forme, graine=0, faux=.12):
    """Un morceau de plan tel que la vidéo le montre : lettres parfois fausses, et l'aspect de chaque case."""
    g = np.random.default_rng(graine)
    y, x = coin
    v = [l[x:x + forme[1]] for l in plan[y:y + forme[0]]]
    n = np.array([[".#~b".find(c) for c in l] for l in v])
    aspects = g.normal(size=(4, 12))[n] + g.normal(size=(*n.shape, 12)) * .5
    lettres = np.array(list(".#~b"))[np.where(g.random(n.shape) < faux, g.integers(0, 4, n.shape), n)]
    lettres[(n < 0) | (g.random(n.shape) < .05)] = "?"
    return ["".join(l) for l in lettres], aspects


def quelques_plans():
    return cartes.bibliotheque()["plans"][:1155:29]


def test_la_bibliotheque_est_complete_et_bien_formee():
    plans = cartes.bibliotheque()["plans"]
    images = [n for p in plans for n in p["images"]]
    assert len(images) == len(set(images)) == 1399 and len(plans) == 1155
    assert all(len({len(l) for l in p["lignes"]}) == 1 and set("".join(p["lignes"])) <= set(".#Xrsc~b?") for p in plans)


def test_une_carte_vue_en_partie_est_retrouvee_a_la_bonne_place():
    plans = quelques_plans()
    choisi = next(p for p in plans if len(p["lignes"]) == 33)
    r = cartes.identifier([vue_bruitee(cartes.simplifier(choisi["lignes"]), (8, 0), (22, len(choisi["lignes"][0])))], plans)
    assert r["plan"] is choisi and (r["colonne"], r["ligne"], r["tourne"]) == (0, 8, False)


def test_l_equipe_d_en_face_voit_la_carte_retournee():
    gros = np.random.default_rng(3).choice(list("...#~b"), (17, 9))
    plan = dict(images=[1], lignes=["".join(gros[j // 2, i // 2] for i in range(17)) for j in range(33)])
    r = cartes.identifier([vue_bruitee(cartes.tourner(plan["lignes"]), (0, 0), (24, 17))], [plan, *quelques_plans()])
    assert r["plan"] is plan and r["tourne"] and (r["colonne"], r["ligne"]) == (0, 0)


def test_une_carte_absente_du_catalogue_est_dite_inconnue():
    plans = quelques_plans()
    choisi = next(p for p in plans if len(p["lignes"]) == 33)
    lecture = vue_bruitee(cartes.simplifier(choisi["lignes"]), (8, 0), (22, len(choisi["lignes"][0])))
    assert cartes.identifier([lecture], [p for p in plans if p is not choisi]) is None


def test_la_fiche_d_une_carte_compte_ce_qu_elle_contient():
    f = catalogue.fiche(dict(images=[1], lignes=["." * 21] * 32 + ["#" * 9 + "X~b" + "." * 9]))
    assert (f["blocs_indestructibles"], f["eau"], f["buissons"], f["zone_ouverte"]) == (1, .1, .1, 21)
    assert catalogue.passages(np.array([[1, 0, 1], [1, 0, 1], [0, 0, 0], [0, 0, 0]], bool)) == 1
    assert catalogue.ligne_de_tir(np.zeros((41, 41), bool)) > catalogue.ligne_de_tir(np.eye(41, dtype=bool))
    assert cartes.nom_de([944, 945]) == "Skull Creek (Survivant solo, Survivant duo)" and cartes.nom_de([1390]) == "sans nom connu"


def test_la_carte_reconnue_remplace_le_terrain_lu_a_la_meme_place():
    plan = dict(images=[7], lignes=["..#", "bX~", "c.."])
    grille = terrain.Grille.__new__(terrain.Grille)
    grille.plan, grille.origine = terrain.Plan((0, 1280), (1., 1.), (0., 0.)), np.array([10, 20])
    scene = dict(debut=0, fin=9, derive=[(0, 0., 0.)], origine=[10, 20], lignes=["?#"], certitude=[[1, 1]])
    s = terrain.avec_carte(scene, dict(plan=plan, colonne=-1, ligne=0, tourne=False, points=200., autre=20., variantes=[]), grille)
    assert s["origine"] == [11, 20] and s["lignes"] == ["..#", "b#~", "..."] and s["detail"][1] == "bX~"
    assert terrain.terrain_en(s, *terrain.case_de(s, *terrain.place_de(s, 2, 1, 0), 0)) == "~"


# --- Trois contre trois -------------------------------------------------------------

def bandeau(nous=(1, 1, 1), eux=(1, 1, 1), manches=(None, None, None)):
    image = np.full((592, 1280, 3), 90, np.uint8)
    image[8:52, 60:250], image[8:52, 1060:1240] = (90, 40, 10), (25, 5, 80)
    for debouts, places in ((nous, interface.NOTRES), (eux, interface.LEURS)):
        for d, x in zip(debouts, places):
            cv2.rectangle(image, (x - 20, 12), (x + 20, 50), (200, 200, 190), -1)
            if not d:
                cv2.line(image, (x - 20, 52), (x + 20, 12), (20, 20, 240), 9)
    for m, x in zip(manches, interface.MANCHES):
        cv2.circle(image, (x, 32), 8, {None: (230, 230, 230), "nous": (250, 170, 30), "eux": (20, 20, 240)}[m], 4)
    return image


def test_les_bandeaux_disent_qui_est_debout_et_qui_mene():
    e = interface.equipes(bandeau((1, 0, 1), (0, 0, 1), ("nous", "eux", None)))
    assert e == dict(nous=[True, False, True], eux=[False, False, True], manches=["nous", "eux", None])
    assert interface.equipes(np.full((592, 1280, 3), HERBE, np.uint8)) is None


def test_une_nouvelle_manche_recommence_la_carte():
    e = lambda n, m: dict(points=50, equipes=dict(nous=[True] * n + [False] * (3 - n), eux=[True] * m + [False] * (3 - m)))
    etat = [e(3, 3)] * 4 + [e(2, 1)] * 3 + [e(2, 0)] * 3 + [e(3, 3)] * 5
    assert terrain.scenes(etat) == [(0, 10), (10, 15)]


def test_bande_du_jeu_sans_la_legende():
    """Une légende au-dessus du jeu, dans une vidéo verticale, n'agrandit pas le cadre."""
    vue = np.zeros((1024, 576, 3), np.uint8)
    vue[327:344], vue[378:646], vue[769:779] = 200, 90, 200
    assert extraire._bandes_noires([vue], 1) == (378, 646)
    vue[500:503] = 0        # un trait sombre dans le jeu ne le coupe pas en deux
    assert extraire._bandes_noires([vue], 1) == (378, 646)


def test_bandeau_des_deux_equipes():
    vue = np.full((592, 1280, 3), 60, np.uint8)
    assert interface.bandeau_fixe([vue] * 4, (0, 1280)) is None
    cv2.rectangle(vue, (10, 10), (110, 45), (200, 60, 10), -1)
    cv2.rectangle(vue, (1170, 10), (1270, 45), (30, 10, 190), -1)
    bandeau = interface.bandeau_fixe([vue] * 4, (0, 1280))
    assert interface.bandeau_visible(vue, bandeau) == 2
    vue[:, 1100:] = 60
    assert interface.bandeau_visible(vue, bandeau) == 1


def test_bornes_de_la_partie():
    """Le coffre presque cassé ne finit pas la partie ; un écran bleu plus tard ne la rallonge pas."""
    assert analyser.bornes([(0, 0), (1, 1), (2, 2), (3, 1), (4, 2), (5, 0), (6, 1), (7, 0), (8, 0), (9, 1)]) == (2, 6)
    assert analyser.bornes([(0, 0), (1, 1)]) == (0, None)


# --- Score, gemmes et coffres ---------------------------------------------------------

def _ecrire(image, texte, centre, taille=26):
    toile = Image.fromarray(image[:, :, ::-1])
    police = ImageFont.truetype(str(Path(__file__).parent.parent / "police/LilitaOne-Regular.ttf"), taille)
    ImageDraw.Draw(toile).text(centre, str(texte), font=police, fill=(255, 255, 255), anchor="mm")
    image[:] = np.array(toile)[:, :, ::-1]


def _teinte(t, s, v):
    return tuple(int(c) for c in cv2.cvtColor(np.uint8([[[t, s, v]]]), cv2.COLOR_HSV2BGR)[0, 0])


def ecran_buts(nous, eux):
    image = np.full((592, 1280, 3), HERBE, np.uint8)
    for x, n, t in ((45, nous, 112), (1115, eux, 175)):
        cv2.rectangle(image, (x, 14), (x + 120, 52), _teinte(t, 250, 110), -1)
        _ecrire(image, n, (x + 60, 33))
    return image


def ecran_gemmes(nous, eux):
    image = np.full((592, 1280, 3), HERBE, np.uint8)
    for n, x, sens, vide, plein in ((nous, 40, 1, (112, 250, 154), (103, 245, 240)), (eux, 1240, -1, (175, 255, 104), (175, 225, 240))):
        a, b = sorted((x + sens * 20, x + sens * 226))
        cv2.rectangle(image, (a, 14), (b, 52), _teinte(*vide), -1)
        if n:
            a, b = sorted((x + sens * 20, x + sens * (22 + round(20.4 * min(n, 10)))))
            cv2.rectangle(image, (a, 14), (b, 52), _teinte(*plein), -1)
        cv2.fillPoly(image, [np.array([[x, 10], [x + 20, 21], [x + 20, 45], [x, 56], [x - 20, 45], [x - 20, 21]])], _teinte(135, 180, 225))
        _ecrire(image, n, (x, 32), 24)
    return image


def ecran_coffres(nous, eux):
    image = np.full((592, 1280, 3), HERBE, np.uint8)
    for n, x, l, c in ((nous, 22, 132, (99, 130, 255)), (eux, 1129, 129, (176, 235, 235))):
        cv2.rectangle(image, (x, 6), (x + l, 24), _teinte(115, 125, 63), -1)
        if n:
            cv2.rectangle(image, (x + 2, 6), (x + round(l * n / 100), 24), _teinte(*c), -1)
    return image


@pytest.mark.parametrize("dessin, sorte, lus, marge", [
    (ecran_buts, "points", [(0, 0), (1, 0), (2, 1), (0, 3)], 0),
    (ecran_gemmes, "gemmes", [(0, 0), (4, 2), (9, 7), (10, 3), (5, 12), (14, 0)], 0),
    (ecran_coffres, "pourcent", [(100, 100), (73, 85), (27, 7), (50, 0)], 2),
])
def test_lit_le_score_des_trois_modes(dessin, sorte, lus, marge):
    zone = (0, 1280)
    forme = score.presentation([dessin(*q) for q in lus], zone)
    assert forme and forme["sorte"] == sorte
    for q in lus:
        r = score.lire_score(dessin(*q), zone, forme)
        assert None not in r and all(abs(a - b) <= marge for a, b in zip(r, q)), (r, q)


def test_un_score_cache_n_est_pas_invente():
    zone, vide = (0, 1280), np.full((592, 1280, 3), HERBE, np.uint8)
    assert score.presentation([vide] * 6, zone) is None
    assert score.lire_score(vide, zone, None) is None
    for dessin in (ecran_buts, ecran_gemmes, ecran_coffres):
        forme = score.presentation([dessin(3, 2)] * 4 + [dessin(100, 100)] * 2 if dessin is ecran_coffres else [dessin(3, 2)] * 4, zone)
        assert score.lire_score(vide, zone, forme) == [None, None]


def test_deux_indices_qui_se_contredisent_ne_donnent_rien():
    image, autre = ecran_gemmes(4, 2), ecran_gemmes(7, 2)
    image[:, 62:300] = autre[:, 62:300]                 # l'hexagone dit 4, la barre dit 7
    assert score.lire_score(image, (0, 1280), dict(sorte="gemmes")) == [None, 2]


def test_une_valeur_ne_compte_que_si_elle_tient():
    lu = [(k / 10, 0) for k in range(10)] + [(1.0, 7)] + [(1 + k / 10, None if k % 2 else 1) for k in range(1, 12)]
    assert score.tenir(lu, .4) == [(0.0, 0), (1.2, 1)]


def _partie(sorte, suite):
    return dict(score=sorte, etat=[dict(t=k + i / 10, score=list(q)) for k, q in enumerate(suite) for i in range(10)])


def test_le_bilan_raconte_le_score():
    dit = score.raconter(_partie("points", [(0, 0), (1, 0), (1, 1), (0, 0)]), lambda t: str(int(t)))
    assert "Score, dernière lecture : 0 pour vous, 0 pour eux" in dit
    assert "1 : vous marquez (1)" in dit and "2 : ils marquent (1)" in dit and "une autre partie" in dit
    dit = score.raconter(_partie("gemmes", [(9, 0), (10, 0), (4, 0), (4, 6)]), lambda t: str(int(t)))
    assert "1 : vous avez au moins 10 gemmes" in dit and "2 : vous passez de 10 à 4 gemmes" in dit
    dit = score.raconter(_partie("pourcent", [(100, 100), (90, 100), (80, 100), (80, 100), (80, 0)]), lambda t: str(int(t)))
    assert "1 : votre coffre passe de 100 à 80 %" in dit and "leur coffre passe de 100 à 0 % : détruit" in dit
    assert "n'a pas pu être lu" in score.raconter(dict(etat=[]), str)


def test_un_coffre_fort_n_est_pas_un_joueur():
    assert analyser.est_un_coffre([53984, None, 53984, 42000, 38046, 21000])
    assert not analyser.est_un_coffre([10880] * 20 + [40000]) and not analyser.est_un_coffre([42000, None])


def test_la_mesure_du_score_separe_illisible_et_faux():
    assert comparer_score({1: [1, None], 2: [3, 0]}, {"1": [1, 2], "2": [4, None], "3": [0, 0]}) == (1, 3, 1, 5)
    assert comparer_score({2: [3, 0]}, {"2": [4, 0]}, marge=1) == (2, 0, 0, 2)


def test_le_bandeau_des_eliminations_est_brouille_des_deux_cotes():
    image = np.random.default_rng(0).integers(0, 255, (592, 1280, 3), np.uint8)
    une, deux = image.copy(), image.copy()
    masquer_pseudos(une, (0, 1280), [])
    masquer_pseudos(deux, (0, 1280), [], True)
    assert (une[70:140, 1000:1270] == image[70:140, 1000:1270]).all() and deux[70:140, 1000:1270].std(axis=0).max() < 3


# --- Modes à deux équipes : le réseau reconnaît l'étiquette entière ---

CAMPS = dict(ennemi=((70, 60, 230), (170, 130, 235)), allie=((250, 200, 40), (250, 215, 110)), moi=((60, 225, 70), (60, 230, 60)))     # barre, pseudo
SABLE = (110, 165, 235)


def scene_a_deux(unites, fond=SABLE):
    """(camp, centre x, haut y, vie, part pleine) : pseudo, nombre et barre, sur un sable clair."""
    image = np.full((592, 1280, 3), fond, np.uint8)
    for camp, x, y, vie, part in unites:
        barre, encre = CAMPS[camp]
        l = largeur_barre(y, camp == "moi")
        g, d = int(x - l / 2), int(x + l / 2)
        image[max(0, y - 1):y + 8, g - 2:d + 2] = NOIR
        image[y:y + 7, g:int(g + l * part)] = barre
        im = Image.fromarray(image)
        police = ImageFont.truetype(str(VISION / "police/LilitaOne-Regular.ttf"), 12)
        ImageDraw.Draw(im).text((x, y - 17), "Joueur", font=police, fill=encre, stroke_width=1, stroke_fill=tuple(c // 3 for c in encre), anchor="mm")
        image = ecrire(np.array(im), str(vie), x, y - 5, 12)
    return image


def test_a_deux_equipes_chaque_camp_est_reconnu():
    attendus = [("moi", 640, 240, 4300, 1), ("allie", 420, 330, 6100, .8), ("ennemi", 860, 120, 2678, .6)]
    trouves = detecter(scene_a_deux(attendus), (2, 1278), equipe=True)
    assert sorted(u.type for u in trouves) == ["allie", "ennemi", "moi"]
    for camp, x, y, vie, _ in attendus:
        u = next(u for u in trouves if u.type == camp)
        assert abs(u.x - x) < 6 and abs(u.y - y) < 6 and u.vie == vie


def test_un_ennemi_tout_en_haut_de_l_ecran_est_vu():
    """Le pseudo y est coupé, et l'ancienne version ignorait cette zone autour de la minuterie."""
    trouves = detecter(scene_a_deux([("ennemi", 650, 18, 5200, 1)]), (2, 1278), equipe=True)
    assert [u.type for u in trouves] == ["ennemi"] and abs(trouves[0].x - 650) < 6


def test_une_barre_rouge_sans_nombre_ni_pseudo_n_est_pas_un_ennemi():
    image = np.full((592, 1280, 3), SABLE, np.uint8)
    for x in range(200, 1000, 130):         # bords de toits rouges
        cv2.rectangle(image, (x, 300), (x + 52, 307), ROUGE, -1)
        cv2.rectangle(image, (x, 290), (x + 52, 299), NOIR, -1)
        cv2.circle(image, (x + 26, 420), 12, (250, 250, 250), -1)      # ballons
    assert detecter(image, (2, 1278), equipe=True) == []


def test_elimine_on_ne_me_cherche_plus():
    image = scene_a_deux([("moi", 640, 240, 4300, 1), ("ennemi", 860, 120, 2678, .6)])
    assert [u.type for u in detecter(image, (2, 1278), equipe=True, joueur=False)] == ["ennemi"]

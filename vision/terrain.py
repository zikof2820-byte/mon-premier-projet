"""Murs, eau et buissons : la vidéo est mise à plat, case par case, puis chaque case est reconnue.

La caméra étant suivie, une même case est vue des dizaines de fois : ce qui bouge s'efface.
"""
from functools import lru_cache
from itertools import groupby
from pathlib import Path

import cv2
import numpy as np

import cartes
from extraire import images
from suivre import vers_ecran, vers_sol

CASE = (.987, .982)                       # taille habituelle d'une case dans l'unité du suivi, affinée ensuite
PX = 24                                   # pixels par case une fois à plat
BOUTONS = ((0, 0, 420, 145), (1040, 120, 1167, 190), (1075, 190, 1167, 270), (0, 370, 335, 592), (780, 370, 1167, 592))

# en 3 contre 3 : portraits, manches, annonces d'élimination, bulle, sticks et boutons
BOUTONS_EQUIPE = ((0, 0, 275, 52), (575, 0, 705, 52), (1005, 0, 1280, 52), (0, 90, 250, 175), (1020, 60, 1280, 180), (1070, 185, 1185, 290),
                  (0, 370, 335, 592), (770, 390, 1190, 592), (1010, 290, 1190, 390))


class Plan:
    """Vue de dessus d'une image, sur une fenêtre de cases entières de la carte.

    `case` : taille d'une case dans l'unité du suivi ; `phase` : où commence la case (0, 0).
    """

    def __init__(self, zone, case=(1., 1.), phase=(0., 0.), boutons=BOUTONS):
        self.boutons, self.zone, self.case, self.phase = boutons, zone, np.array(case, float), np.array(phase, float)
        x, y = vers_sol(np.array([zone[0], zone[1], zone[0], zone[1]]), np.array([0, 0, 592, 592]))
        self.bas, self.haut = np.array([x.min(), y.min()]), np.array([x.max(), y.max()])
        self.utile = np.zeros((592, 1280), np.uint8)
        self.utile[4:588, zone[0] + 10:zone[1] - 12] = 1
        for x0, y0, x1, y1 in boutons:
            self.utile[y0:y1, x0:x1] = 0

    def cases(self, p):
        """Position du suivi -> position en cases de la carte."""
        return (np.asarray(p, float) - self.phase) / self.case

    def ecran(self, c, camera):
        """Position en cases -> pixel de l'image."""
        p = np.asarray(c, float) * self.case + self.phase - camera
        return np.stack(vers_ecran(p[..., 0], p[..., 1]), -1)

    def fenetre(self, camera):
        """Première case et nombre de cases visibles."""
        a = np.floor(self.cases(self.bas + camera)).astype(int)
        return a, np.ceil(self.cases(self.haut + camera)).astype(int) - a

    def a_plat(self, image, camera, masque=None):
        """(case en haut à gauche, image à plat, endroits vraiment vus)."""
        a, n = self.fenetre(camera)
        coins = np.array([[0, 0], [n[0], 0], [0, n[1]], [n[0], n[1]]])
        m = cv2.getPerspectiveTransform(self.ecran(coins + a, camera).astype(np.float32), (coins * PX - .5).astype(np.float32))
        t = (int(n[0]) * PX, int(n[1]) * PX)
        return (a, cv2.warpPerspective(image, m, t, flags=cv2.INTER_LINEAR),
                cv2.warpPerspective(self.utile if masque is None else self.utile & masque, m, t, flags=cv2.INTER_NEAREST))


def scenes(etat, minimum=8):
    """Une coupure dans la vidéo fait perdre la caméra : la carte repart alors de zéro. Une nouvelle manche aussi."""
    out, debut, finie = [], 0, False
    for i, e in enumerate(etat):
        camps, reprise = e.get("equipes"), False
        if camps:
            debout = sum(camps["nous"]), sum(camps["eux"])
            reprise = finie and debout == (3, 3)
            finie = not reprise and (finie or 0 in debout)
        if (e["points"] < minimum or reprise) and i:
            out.append((debut, i))
            debut = i
    out.append((debut, len(etat)))
    return out


class Carte:
    """La carte d'une scène, vue de dessus, qui s'agrandit et se corrige au fil des images."""

    COTE = 110                            # cases au plus ; une carte de Survivant en fait 60

    def __init__(self, plan, positions):
        """`positions` : celles de la caméra pendant la scène, pour savoir quelle place prévoir."""
        self.plan, self.derive = plan, np.zeros(2)
        c = plan.cases(positions)
        a, b = np.floor(c.min(axis=0) + plan.bas / plan.case) - 3, np.ceil(c.max(axis=0) + plan.haut / plan.case) + 3
        self.origine, n = a.astype(int), np.minimum(b - a, self.COTE).astype(int)
        m = (int(n[1]) * PX, int(n[0]) * PX)
        self.somme, self.poids = np.zeros((*m, 3), np.float32), np.zeros(m, np.float32)

    def _place(self, a, forme):
        x, y = (a - self.origine) * PX
        return (slice(max(0, y), y + forme[0]), slice(max(0, x), x + forme[1])) if x >= 0 and y >= 0 else None

    def recaler(self, a, plat, vu):
        """Écart, en cases, entre cette image et la carte déjà vue. None si on ne sait pas."""
        ici = self._place(a, plat.shape)
        if ici is None or self.poids[ici].shape != vu.shape:
            return None
        poids = self.poids[ici]
        deja = np.clip(self.somme[ici] / np.maximum(poids, 1e-3)[..., None], 0, 255).astype(np.uint8)
        commun = cv2.erode(((vu > 0) & (poids > .5)).astype(np.uint8), np.ones((9, 9), np.uint8))
        if commun.mean() < .2:
            return None
        g0, g1 = cv2.cvtColor(plat, cv2.COLOR_BGR2GRAY), cv2.cvtColor(deja, cv2.COLOR_BGR2GRAY)
        p = cv2.goodFeaturesToTrack(g0, 200, .01, 8, mask=commun)
        if p is None or len(p) < 20:
            return None
        q, ok, _ = cv2.calcOpticalFlowPyrLK(g0, g1, p, None, winSize=(31, 31), maxLevel=2)
        d = (q - p).reshape(-1, 2)[ok.ravel() == 1] / PX
        if len(d) < 20:
            return None
        milieu = np.median(d, axis=0)
        bon = np.abs(d - milieu).max(axis=1) < .12
        return d[bon].mean(axis=0) if bon.sum() >= 20 and bon.mean() > .35 and np.abs(milieu).max() < .7 else None

    def ajouter(self, image, camera, masque=None):
        """Pose une image sur la carte. Rend (case en haut à gauche, image à plat, endroits vus)."""
        for _ in range(2):
            a, plat, vu = self.plan.a_plat(image, camera + self.derive, masque)
            d = self.recaler(a, plat, vu)
            if d is None or np.abs(d).max() < .015:
                break
            self.derive = self.derive + d * self.plan.case
        self.poser(a, plat, vu)
        return a, plat, vu

    def poser(self, a, plat, vu):
        ici = self._place(a, plat.shape)
        if ici is not None and self.poids[ici].shape == vu.shape:
            v = vu > 0
            self.somme[ici][v] += plat[v]
            self.poids[ici][v] += 1

    def vue(self):
        return np.clip(self.somme / np.maximum(self.poids, 1e-3)[..., None], 0, 255).astype(np.uint8)


def cacher_unites(unites, zone_px=(592, 1280)):
    """Masque sans les unités ni leurs étiquettes : [(x barre, y barre, x pieds, y pieds)]."""
    m = np.ones(zone_px, np.uint8)
    for x, y, px, py in unites:
        cv2.rectangle(m, (int(x) - 46, int(y) - 38), (int(x) + 46, int(y) + 14), 0, -1)
        cv2.ellipse(m, (int(px), int(py) - 14), (40, 46), 0, 0, 360, 0, -1)
    return m


HAUTEUR = .72                             # un mur ou un buisson se voit plus haut que sa place au sol, en cases


def _traits(carte):
    """Bords droits de la carte reconstruite : positions en cases, verticaux puis horizontaux."""
    v, sur = carte.vue(), cv2.erode((carte.poids > 1).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    out = []
    for axe in (0, 1):
        g = np.abs(cv2.Sobel(v, cv2.CV_32F, 1 - axe, axe, ksize=3)).max(axis=2)
        long = cv2.blur((g > 90).astype(np.float32), (1, 19) if axe == 0 else (19, 1)) > .75
        out.append((np.argwhere(long & sur)[:, 1 - axe] + .5) / PX + carte.origine[axe])
    return out


def affiner(carte):
    """Propositions de grille, de la plus à la moins probable : [(taille, phase)] dans l'unité du suivi.

    La carte entière donne la taille au millième. En hauteur, deux familles de bords se superposent :
    le haut des murs et des buissons, puis l'eau et le pied des murs, HAUTEUR plus bas."""
    tailles, plis = [], []
    for x in _traits(carte):
        if len(x) < 100:
            tailles.append(1.)
            plis.append(np.ones(48))
            continue
        x = x[::1 + len(x) // 20000]
        essais = np.arange(.975, 1.0251, .0005)
        t = float(essais[int(np.argmax([abs(np.exp(2j * np.pi * x / e).mean()) for e in essais]))])
        h = np.bincount(np.floor(x / t % 1 * 48).astype(int), minlength=48).astype(float)
        tailles.append(t)
        plis.append(np.convolve(np.r_[h[-3:], h, h[:3]], np.ones(7) / 7, "valid"))
    px = (int(np.argmax(plis[0])) + .5) / 48
    haut = plis[1] + .5 * np.roll(plis[1], -round(48 * HAUTEUR))
    propositions = []
    for k in np.argsort(-haut):
        if all(min(abs(k - q), 48 - abs(k - q)) > 7 for q in propositions):
            propositions.append(int(k))
        if len(propositions) == 3:
            break
    case, phase = carte.plan.case, carte.plan.phase
    t = np.array(tailles)
    return [(tuple(case * t), tuple(phase + case * t * np.array([px, (k + .5) / 48]))) for k in propositions]


CLASSES = ".#~b"                          # sol, mur, eau, buisson
FIN = PX // 2                             # pixels par case pour le réseau


def couleur_du_sol(petit, vu):
    """La teinte unie la plus répandue : partout où l'on marche."""
    g = cv2.cvtColor(petit, cv2.COLOR_BGR2GRAY)
    lisse = (cv2.dilate(g, np.ones((3, 3), np.uint8)) - cv2.erode(g, np.ones((3, 3), np.uint8)) < 10) & vu
    p = petit[lisse if lisse.sum() > 200 else vu]
    if not len(p):
        return np.zeros(3, np.float32)
    code = (p // 16).astype(int) @ np.array([1, 16, 256])
    return np.median(p[code == np.bincount(code).argmax()], axis=0).astype(np.float32)


def entree(petit, vu):
    """Ce que voit le réseau : les couleurs, leur écart avec le sol, et les endroits connus."""
    sol = couleur_du_sol(petit, vu)
    x = np.where(vu[..., None], petit, sol).astype(np.float32)
    return np.concatenate([x / 255 - .5, (x - sol) / 128, vu[..., None].astype(np.float32)], 2).transpose(2, 0, 1)


@lru_cache(maxsize=1)
def _reseau():
    import onnxruntime as ort
    o = ort.SessionOptions()
    o.log_severity_level = 3
    return ort.InferenceSession(str(Path(__file__).parent / "lecteur_terrain.onnx"), o, providers=["CPUExecutionProvider"])


def visibles(vu):
    """Cases dont on a vu le haut et l'essentiel de la place au sol."""
    h, l = vu.shape[0] // FIN, vu.shape[1] // FIN
    part = vu[:h * FIN, :l * FIN].reshape(h, FIN, l, FIN).mean(axis=(1, 3))
    out = np.zeros((h, l), bool)
    out[:-1] = (part[:-1] > .95) & (part[1:] > .6)
    return out


def reconnaitre(petit, vu):
    """Probabilité de chaque classe pour chaque case (classe, ligne, colonne)."""
    return _reseau().run(None, {"x": entree(petit, vu)[None]})[0][0]


class Grille:
    """La grille retenue pour une scène : passe d'une carte brute à une carte de 12 pixels par case."""

    def __init__(self, plan, origine, forme, case, phase):
        self.plan = Plan(plan.zone, case, phase)
        coins = np.array([[0, 0], [forme[1], 0], [0, forme[0]], [forme[1], forme[0]]], float)
        fin = self.plan.cases((coins / PX + origine) * plan.case + plan.phase)
        self.origine = np.floor(fin.min(axis=0) + .5).astype(int)
        n = np.ceil(fin.max(axis=0) - self.origine).astype(int)
        self.taille = (int(n[0]) * FIN, int(n[1]) * FIN)
        self.m = cv2.getPerspectiveTransform(coins.astype(np.float32), ((fin - self.origine) * FIN).astype(np.float32))

    def regarder(self, vue, poids, minimum=1):
        vue = cv2.blur(vue, (2, 2))
        petit = cv2.warpPerspective(vue, self.m, self.taille, flags=cv2.INTER_LINEAR)
        vu = cv2.warpPerspective((poids > minimum).astype(np.uint8), self.m, self.taille, flags=cv2.INTER_NEAREST) > 0
        return petit, vu


def lire_scene(suite, plan, positions):
    """`suite` : (numéro, image, caméra, unités) d'une même scène."""
    entiere, derive = Carte(plan, positions), []
    for n, image, camera, unites in suite:
        entiere.ajouter(image, camera, cacher_unites(unites))
        derive.append((n, *entiere.derive))
    if len(derive) < 4:
        return None
    # la bonne hauteur de grille est celle où le réseau est le plus sûr de lui
    vue, essais = entiere.vue(), []
    for case, phase in affiner(entiere):
        g = Grille(plan, entiere.origine, entiere.poids.shape, case, phase)
        petit, vu = g.regarder(vue, entiere.poids)
        p, ok = reconnaitre(petit, vu), visibles(vu)
        essais.append((float(np.log(p.max(axis=0)[ok]).mean()) if ok.any() else -9., g, p, ok, petit))
    essais.sort(key=lambda e: -e[0])
    lectures = [dict(grille=g, p=p, ok=ok, petit=petit, derive=derive, note=note) for note, g, p, ok, petit in essais if ok.any()]
    return dict(lectures[0], autres=lectures[1:]) if lectures else None


def aspect(petit, forme):
    """Aspect de chaque case, son haut puis sa place au sol : couleurs moyennes et grain."""
    h, l = forme
    lab = cv2.cvtColor(petit, cv2.COLOR_BGR2LAB).astype(np.float32)
    grain = cv2.absdiff(lab[..., 0], cv2.blur(lab[..., 0], (3, 3)))
    lab, grain, out = np.pad(lab, ((0, FIN), (0, 0), (0, 0)), "edge"), np.pad(grain, ((0, FIN), (0, 0)), "edge"), []
    for dy in (0, round(FIN * HAUTEUR)):
        z = lab[dy:dy + h * FIN, :l * FIN].reshape(h, 2, FIN // 2, l, 2, FIN // 2, 3).mean(axis=(2, 5))
        out += [z.transpose(0, 2, 1, 3, 4).reshape(h, l, -1) / 2,
                grain[dy:dy + h * FIN, :l * FIN].reshape(h, FIN, l, FIN).mean(axis=(1, 3))[..., None] * 8]
    return np.concatenate(out, 2)


def voter(proba, aspects, sigma=12., voisines=40, part=.8, tours=2):
    """Dans une même vidéo, des cases qui se ressemblent sont de même nature : les plus sûres votent.

    `proba` : n x 4, `aspects` : n x d. Ne dépend pas des couleurs du décor."""
    if len(proba) < 3:
        return proba
    k, carre = min(voisines, len(proba) - 1), (aspects ** 2).sum(1)
    v, d2 = np.empty((len(proba), k), np.int32), np.empty((len(proba), k), np.float32)
    for i in range(0, len(proba), 1000):      # par paquets, pour tenir dans la mémoire d'un petit PC
        d = carre[i:i + 1000, None] + carre[None] - 2 * aspects[i:i + 1000] @ aspects.T
        v[i:i + 1000] = np.argpartition(d, k, axis=1)[:, :k]
        d2[i:i + 1000] = np.take_along_axis(d, v[i:i + 1000], 1)
    w = np.exp(-np.maximum(d2, 0) / (2 * sigma ** 2))
    base = q = np.log(proba + 1e-3)
    for _ in range(tours):
        r = np.sort(np.exp(q - q.max(axis=1, keepdims=True)), axis=1)
        poids = w * (1.1 - r[:, -2])[v]       # une case hésitante compte peu
        q = (1 - part) * base + part * (poids[..., None] * q[v]).sum(1) / (poids.sum(1, keepdims=True) + 1e-9)
    q = np.exp(q)
    return q / q.sum(axis=1, keepdims=True)


def passages(s, analyse, marge=.2):
    """Nombre de fois où des pieds de Brawler ont été vus au coeur de chaque case."""
    g, m = s["grille"], np.zeros(s["ok"].shape, int)
    scene = dict(derive=s["derive"], phase=g.plan.phase, case=g.plan.case, origine=g.origine)
    for u in analyse["unites"]:
        for v in u["vus"] if u["type"] != "caisse" else ():
            if v["mode"] == "barre" and s["derive"][0][0] <= v["image"] <= s["derive"][-1][0]:
                p = _dans_la_grille(scene, v["x"], v["y"], v["image"])
                i, j = np.floor(p).astype(int)
                if 0 <= j < m.shape[0] and 0 <= i < m.shape[1] and abs(p - [i, j] - .5).max() < .5 - marge:
                    m[j, i] += 1
    return m


def conclure(brutes, analyse):
    """Corrige les probabilités de toutes les scènes d'une vidéo : passages, puis vote des cases semblables."""
    for s in brutes:
        s["brut"], s["pas"] = s["p"], passages(s, analyse)
        s["p"] = s["p"].copy()
        s["p"][1:3, s["pas"] >= 3] *= .02         # on ne marche ni sur un mur ni sur l'eau
        s["p"] /= s["p"].sum(axis=0)
    if brutes:
        q = voter(np.concatenate([s["p"][:, s["ok"]].T for s in brutes]),
                  np.concatenate([aspect(s["petit"], s["ok"].shape)[s["ok"]] for s in brutes]))
        for s, part in zip(brutes, np.split(q, np.cumsum([s["ok"].sum() for s in brutes])[:-1])):
            s["p"][:, s["ok"]] = part.T
    return brutes


def resumer(s):
    """Une scène en texte : une lettre par case, « ? » là où rien n'a été vu."""
    g, classe = s["grille"], s["p"].argmax(axis=0)
    lettres = np.array(list(CLASSES))[classe]
    lettres[~s["ok"]] = "?"
    return dict(debut=s["derive"][0][0], fin=s["derive"][-1][0], origine=g.origine.tolist(), case=[round(v, 5) for v in map(float, g.plan.case)],
                phase=[round(v, 4) for v in map(float, g.plan.phase)], lignes=["".join(l) for l in lettres],
                certitude=np.round(s["p"].max(axis=0), 2).tolist(),
                derive=[[n, round(float(x), 3), round(float(y), 3)] for n, x, y in s["derive"]])


def scenes_brutes(chemin, analyse, par_seconde=6):
    """Lit la vidéo une fois et rend chaque scène assez longue."""
    etat, pas = analyse["etat"], max(1, round(analyse["cadence"] / analyse["pas"] / par_seconde))
    camera = {e["image"]: np.array(e["camera"]) for e in etat}
    unites = {}
    for u in analyse["unites"]:
        for m in u["vus"]:
            unites.setdefault(m["image"], []).append((*m["barre"], *m["pieds"]))
    parts = [[e["image"] for e in etat[a:b]] for a, b in scenes(etat)]
    parts = [ns for ns in parts if len(ns) >= 5 * pas]
    if not parts:                             # décor sans repère, ou plans trop courts
        return
    # une fois éliminé, l'image est bleutée ; une équipe à zéro, c'est le message de fin de manche
    sombre = {e["image"] for e in etat if e.get("elimine") or ("equipes" in e and not (e["equipes"] and any(e["equipes"]["nous"]) and any(e["equipes"]["eux"])))}
    vide = [e["image"] for e in etat if e["image"] in sombre and not e.get("elimine")]
    if vide:                                  # le message arrive un peu avant que les portraits soient barrés
        n = np.array([e["image"] for e in etat])
        k = np.searchsorted(vide, n)
        loin = np.minimum(np.abs(n - np.array(vide)[np.minimum(k, len(vide) - 1)]), np.abs(n - np.array(vide)[np.maximum(k - 1, 0)]))
        sombre |= set(n[loin < .8 * analyse["cadence"]].tolist())
    ou = {n: k for k, ns in enumerate(parts) for n in ns[1::pas] if n not in sombre}
    plan = Plan(analyse["zone"], CASE, boutons=BOUTONS_EQUIPE if analyse.get("mode") == "3 contre 3" else BOUTONS)
    suite = ((ou[n], n, i, camera[n], unites.get(n, [])) for n, _, i in images(chemin, voulues=set(ou)))
    for k, groupe in groupby(suite, key=lambda e: e[0]):
        s = lire_scene((e[1:] for e in groupe), plan, np.array([camera[n] for n in parts[k]]))
        if s:
            yield s


def lettres(s):
    l = np.array(list(CLASSES))[s["p"].argmax(axis=0)]
    l[~s["ok"]] = "?"
    return ["".join(x) for x in l]


def avec_carte(scene, carte, grille):
    """La carte reconnue remplace la lecture case par case : la scène contient alors tout le plan."""
    lignes = cartes.simplifier(carte["plan"]["lignes"])
    detail = carte["plan"]["lignes"]
    if carte["tourne"]:
        lignes, detail = cartes.tourner(lignes), cartes.tourner(detail)
    return dict(scene, origine=(grille.origine - [carte["colonne"], carte["ligne"]]).tolist(), lignes=lignes, detail=detail,
                case=[round(float(v), 5) for v in grille.plan.case], phase=[round(float(v), 4) for v in grille.plan.phase], certitude=None,
                carte={k: carte[k] for k in ("points", "autre", "tourne", "variantes", "avance") if k in carte} | dict(images=carte["plan"]["images"]))


def lire(chemin, analyse):
    brutes = conclure(list(scenes_brutes(chemin, analyse)), analyse)
    lectures = {k: [(lettres(q), aspect(q["petit"], q["ok"].shape)) for q in [s] + s["autres"]] for k, s in enumerate(brutes)}
    vues = {k: int(s["ok"].sum()) for k, s in enumerate(brutes)}
    trouvees, plans, variantes = {}, [], set()
    # la scène la plus vue d'abord : les autres manches et les plans courts se jouent sur la même carte
    for k in sorted(vues, key=lambda k: -vues[k]):
        carte = cartes.identifier(lectures[k], plans, assez=40.) if plans and vues[k] >= 60 else None
        if carte is None and vues[k] >= cartes.RECOUVRE:
            carte = cartes.identifier(lectures[k])
            variantes |= set(carte["variantes"]) if carte else set()
        if carte:
            trouvees[k] = carte
            plans += [carte["plan"]] if not any(carte["plan"] is p for p in plans) else []
    famille = plans + [p for p in cartes.bibliotheque()["plans"] if variantes & set(p["images"]) and not any(p is q for q in plans)]
    if len(plans) == 1 and len(famille) > 1:
        choisi, avance = cartes.departager([lectures[k][c["lecture"]] for k, c in trouvees.items()], famille)
        autres = sorted({n for p in famille if p is not choisi for n in p["images"]})
        for k, c in trouvees.items():
            r = cartes.reconnaitre(lectures[k][c["lecture"]][0], [choisi], lectures[k][c["lecture"]][1])[0]
            trouvees[k] = dict(r, lecture=c["lecture"], autre=c["autre"], variantes=autres, avance=avance)
    out = []
    for k, s in enumerate(brutes):
        out.append(resumer(s))
        if k in trouvees:
            c = trouvees[k]
            out[-1] = avec_carte(out[-1], c, ([s] + s["autres"])[c["lecture"]]["grille"])
    return out


def _dans_la_grille(scene, x, y, image):
    k = max(0, np.searchsorted([d[0] for d in scene["derive"]], image, side="right") - 1)
    return (np.array([x, y]) + scene["derive"][k][1:] - scene["phase"]) / scene["case"] - [0, HAUTEUR] - scene["origine"]


def case_de(scene, x, y, image):
    """Case de la carte où se trouve une position du suivi : (colonne, ligne)."""
    p = np.floor(_dans_la_grille(scene, x, y, image))
    return int(p[0]), int(p[1])


def place_de(scene, colonne, ligne, image):
    """Centre de cette case dans les positions du suivi : l'inverse de `case_de`."""
    k = max(0, np.searchsorted([d[0] for d in scene["derive"]], image, side="right") - 1)
    p = (np.array([colonne + .5, ligne + .5 + HAUTEUR]) + scene["origine"]) * scene["case"] + scene["phase"] - scene["derive"][k][1:]
    return float(p[0]), float(p[1])


def scene_de(terrain, image):
    return next((s for s in terrain if s["debut"] <= image <= s["fin"]), None)


def terrain_en(scene, colonne, ligne):
    """Lettre de cette case, « ? » si elle n'a pas été vue. Un mur détruit en cours de partie n'est pas signalé."""
    dedans = 0 <= ligne < len(scene["lignes"]) and 0 <= colonne < len(scene["lignes"][0])
    return scene["lignes"][ligne][colonne] if dedans else "?"

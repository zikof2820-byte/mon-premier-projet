# Vision d'ARENA AI : prototype, lot 3

Lit l'enregistrement d'écran d'une partie **déjà jouée** et en tire ce que le cerveau devra savoir : qui est où, avec combien de points de vie, qui tire, où en est la partie, où sont les murs, l'eau et les buissons. Le programme ne touche ni au jeu ni au téléphone, et n'envoie rien sur Internet.

## Utilisation sous Windows

1. Installer Python 3.12 depuis python.org, en cochant « py launcher ».
2. Télécharger le projet et ouvrir le dossier `vision`.
3. Glisser la vidéo de la partie sur `analyser-ma-partie.bat`. La première fois, il installe ce qu'il faut (environ 500 Mo).
4. Lire le bilan affiché, aussi rangé dans `vision/sorties/`.

Filmer **dès l'écran de chargement** : c'est lui qui dit quel joueur a quel Brawler. Le début de la partie est trouvé tout seul. Fermer le navigateur avant de lancer : le programme se limite à la mémoire libre, donc il va plus vite s'il y en a.

## Utilisation en ligne de commande

```
pip install -r vision/requirements.txt
cd vision
python partie.py ma-video.mp4            # analyse et bilan ; --video ajoute la vidéo annotée
python analyser.py ma-video.mp4 --debut 8.2 --fin 54 --nom partie-1
python mesurer.py sorties/partie-1/analyse.json
python -m pytest tests
```

## Résultats sur la première partie (Survivant solo, Shelly)

23 images annotées à l'œil avant de voir ce que le système y trouvait. Elles ont été regardées de nouveau pendant le lot 2 : ce n'est plus une mesure entièrement à l'aveugle. Avec si peu d'images, la vraie valeur est dans l'intervalle.

| Élément | Lot 1 | Lot 2 | Intervalle à 95 % |
|---|---|---|---|
| Joueur trouvé | 22 sur 23 | 22 sur 23 | 79 à 99 % |
| Ennemis trouvés | 16 sur 17 | 16 sur 17 | 73 à 99 % |
| Caisses trouvées | 11 sur 11 | 11 sur 11 | 74 à 100 % |
| Points de vie exacts | 45 sur 47 | 45 sur 47 | 86 à 99 % |
| Cubes | 33 sur 36 | 34 sur 37 | 79 à 97 % |
| Brawlers restants | 23 sur 23 | 23 sur 23 | 86 à 100 % |
| Munitions | 16 sur 16 | 17 sur 17 | 82 à 100 % |
| Super prêt ou non | 22 sur 23 | 22 sur 23 | 79 à 99 % |
| Unités inventées | 0 | 1 | |
| Attaques du joueur (passages de réglage) | 15 sur 16 | 14 sur 16, 1 en trop | |

## Tirs ennemis

| Mesure | Lot 1 | Lot 2 | Valeur de la preuve |
|---|---|---|---|
| Projectiles ennemis vus en vol, première partie | 2 sur 6, 2 faux | 4 sur 6, 0 faux | faible : images de réglage |
| Projectiles ennemis vus en vol, vidéo c | non mesuré | 3 sur 4, 0 faux | faible : images de réglage |
| Projectiles ennemis vus en vol, vidéo b | non mesuré | 0 sur 1 | à l'aveugle, un seul cas |
| Coups reçus par le joueur, vidéo b | n'existait pas | 8 sur 8, aucun inventé | à l'aveugle |

Les coups reçus sont déduits de la vie du joueur. Ils couvrent aussi les tirs à bout portant, trop courts pour être vus en vol. Les 8 montants sont justes, dont un corrigé après la mesure à l'aveugle.

**Voir venir les tirs n'est pas encore assez sûr pour apprendre à esquiver.**

## Murs, eau et buissons

Les images sont mises à plat et recollées en une carte vue du dessus, puis un petit réseau dit la nature de chaque case. Les cases qui se ressemblent dans la même vidéo votent ensemble, et une case où l'on a vu marcher un Brawler ne peut être ni un mur ni de l'eau.

Deux vidéos ont servi à l'entraînement et aux réglages (la première partie et c). Les deux autres (a et b) ont des décors différents. Leurs cases ont été annotées à l'œil, puis le système a été gelé et lancé une seule fois :

| Cases bien lues | Vidéo b, cimetière | Vidéo a, désert | Première partie (entraînement) |
|---|---|---|---|
| Sol | 1004 sur 1007 | 735 sur 736 | 801 sur 809 |
| Buissons | 193 sur 194 | 154 sur 157 | 58 sur 60 |
| Eau | 71 sur 112 | 11 sur 13 | 69 sur 72 |
| Murs | **43 sur 76** | **99 sur 176** | 120 sur 148 |
| Toutes les cases | 1311 sur 1389 (94 %) | 999 sur 1082 (92 %) | 1048 sur 1089 (96 %) |

- Une case lue « mur » l'est presque toujours : 3 erreurs pour 142 cases justes sur a et b. C'est l'inverse qui manque : près d'un obstacle sur deux (110 sur 252) est lu comme du sol ou un buisson.
- Tri fait après la mesure : murs massifs 138 sur 159, **petits obstacles (souches, barrières, tas de crânes, cactus) 4 sur 93**.
- L'eau manque surtout sur sa première rangée, en haut du bassin.
- Les palmiers qui bloquent le passage sont souvent lus « buisson ».
- Le total est tiré vers le haut par le sol, la case la plus fréquente.
- Les barrières et les tas de crânes sont comptés comme des murs d'après leur seul aspect.
- Les murs détruits pendant la partie ne sont pas signalés. Un essai n'a donné que de fausses alertes (11, aucune vraie), il a été retiré ; cela a changé une seule case de b, depuis lue juste.
- **a et b ont maintenant été vues** : le prochain réglage devra être vérifié sur d'autres vidéos.

## Autres vidéos

Trois vidéos publiées par d'autres joueurs, gardées hors de GitHub, ont servi à vérifier que cela marche ailleurs :

| | Vidéo b, jamais utilisée pour les tirs | Vidéo c, recadrée |
|---|---|---|
| Joueur trouvé, lot 1 | 142 sur 160 | 116 sur 153 |
| Joueur trouvé, lot 2 | 152 sur 160 | 139 sur 153 |
| Points de vie lus juste | 42 sur 42 | 34 sur 38 |

Des extraits de b ont servi à entraîner le lecteur de points de vie, aucun de c. Dans la troisième (a), la barre du joueur est bleue, un réglage du jeu qui n'est pas géré : seul le terrain y est mesuré.

## Vitesse et mémoire

Mesuré sur un serveur à 4 cœurs, pour 46 secondes de partie :

| | Lot 1 | Lot 2 |
|---|---|---|
| Durée totale, 4 lecteurs | 122 s | 55 s |
| Durée totale, 2 lecteurs | non mesuré | 71 s |
| Mémoire, 4 lecteurs | 0,9 Go | 1,1 Go |
| Mémoire, 2 lecteurs | non mesuré | 0,8 Go |

- La lecture du terrain ajoute de 12 à 32 secondes par vidéo sur ce serveur, et moins de 300 Mo pour cette étape. Elle n'est pas comptée dans le tableau.
- Installé et essayé sous Windows par GitHub à chaque envoi (`.github/workflows/vision.yml`), avec une vidéo dessinée.
- La détection et les deux lecteurs donnent les mêmes résultats sur un processeur Atom simulé, sans instructions AVX, comme le Pentium Silver N6000.
- **Jamais essayé sur l'ordinateur visé** : la durée réelle y est inconnue.

## Limites

- Trois parties lues, peu d'images annotées. Rien ne prouve encore que cela marche sur toutes les cartes et tous les modes.
- La place du bouton du Super et la perspective sont mesurées sur la première vidéo.
- Barre du joueur bleue : non gérée.
- Quand un ennemi est collé au joueur, un nombre peut cacher l'autre et la vie être mal lue un instant.
- Les zones au sol des ennemis ne sont pas reconnues comme des attaques.
- Les petits obstacles du décor ne sont presque jamais reconnus dans un décor nouveau.
- Trop lent pour du direct : le programme sert après la partie.

## Fichiers

| Fichier | Rôle |
|---|---|
| `extraire.py` | ouvre et redresse la vidéo |
| `detecter.py` | trouve les barres de vie, donc les unités |
| `interface.py` | lit les nombres, les noms, les munitions, le Super, le compteur |
| `suivre.py` | annule le mouvement de la caméra, suit chaque unité, corrige les lectures isolées fausses |
| `tirs.py` | projectiles, attaques, coups reçus |
| `terrain.py` | carte vue du dessus, puis sol, murs, eau et buissons |
| `analyser.py` | enchaîne le tout |
| `partie.py`, `analyser-ma-partie.bat` | une vidéo donne un bilan en français |
| `machine.py` | s'adapte à la mémoire libre |
| `lecteur_vie.onnx` | petit réseau qui lit les points de vie |
| `lecteur_terrain.onnx` | petit réseau qui reconnaît la nature d'une case |
| `apprentissage/` | entraînement de ces réseaux, inutile pour analyser |
| `mesurer.py` | compare à la vérité annotée |
| `rapport.py` | vidéo annotée, pseudos brouillés |
| `verite/` | annotations faites à l'œil, sans pseudo |
| `police/` | Lilita One, licence libre OFL, sert à reconnaître les chiffres |

Les vidéos et le dossier `sorties/` ne vont jamais sur GitHub.

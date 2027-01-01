# Vision d'ARENA AI : prototype, lot 6

Lit l'enregistrement d'écran d'une partie **déjà jouée** et en tire ce que le cerveau devra savoir : qui est où, avec combien de points de vie, qui tire, où en est la partie, où sont les murs, l'eau et les buissons. Le programme ne touche ni au jeu ni au téléphone, et n'envoie rien sur Internet.

## Utilisation sous Windows

1. Installer Python 3.12 depuis python.org, en cochant « py launcher ».
2. Télécharger le projet et ouvrir le dossier `vision`.
3. Glisser la vidéo de la partie sur `analyser-ma-partie.bat`. La première fois, il installe ce qu'il faut (environ 500 Mo).
4. Lire le bilan affiché, aussi rangé dans `vision/sorties/`.

Filmer **dès l'écran de chargement** : c'est lui qui dit quel joueur a quel Brawler. Le début de la partie est trouvé tout seul. Fermer le navigateur avant de lancer : le programme se limite à la mémoire libre, donc il va plus vite s'il y en a.

Sans rien installer : `python paquet.py destination video.mp4` fabrique un dossier complet pour Windows, Python compris. L'utilisateur double-clique sur `LANCER.bat` et le bilan s'ouvre tout seul dans `RESULTAT.txt`.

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

## Reconnaître la carte

Le terrain lu dans la vidéo est comparé aux 1155 plans du catalogue ([`CARTES.md`](CARTES.md), rangé par mode, et `catalogue.csv`). Une fois la carte reconnue, le système connaît tout le plan, même les coins jamais vus et les petits obstacles. Deux indices servent : la nature lue de chaque case, et le fait que des cases de même nature se ressemblent, quel que soit le décor. S'il n'y a pas assez d'écart avec la carte suivante, il répond « carte inconnue » et garde la lecture case par case.

Réglé sur les parties d, f et g (une même carte). Résultats sur de vraies vidéos :

| Vidéo | Carte trouvée | Juste ? | Rôle de la vidéo |
|---|---|---|---|
| Première partie | Training Island | oui | pas servie aux réglages de la reconnaissance |
| a | Skull Creek | oui | pas servie aux réglages de la reconnaissance |
| b | Dark Passage | oui | pas servie aux réglages de la reconnaissance |
| c | Rockwall Brawl | oui | pas servie aux réglages de la reconnaissance |
| e | n° 1390, sans nom connu | oui | **à l'aveugle, lancée une seule fois** |
| d, f, g | n° 1390, sans nom connu | oui | réglages |
| h, Brawl Ball | Goalkeeper's Dream | oui | **à l'aveugle, code gelé** |
| j, Braquage | Jedna | oui | **à l'aveugle, code gelé** |
| i, Razzia de gemmes | aucune, puis Open Space | oui, après correction | à l'aveugle : échec, l'image était mal recadrée. La reconnaissance elle-même n'a pas été retouchée |

- Huit cartes différentes, cinq modes : Survivant, Hors-jeu, Brawl Ball, Razzia de gemmes et Braquage. **Aucune vraie vidéo n'a encore été essayée en Prime, Zone réservée, Brawl Hockey ni dans les autres modes.**
- Quand on retire la bonne carte du catalogue, le système répond « inconnue » 5 fois sur 5 (a, c, d, f, g).
- En simulation sur les 1155 plans : bonne carte en tête 1155 fois, avec assez d'écart 1038 fois. Les 117 autres sont listées dans `CARTES.md`.
- Des variantes d'une même carte ne diffèrent parfois que de quelques cases : elles sont signalées, le choix entre elles n'est pas garanti.
- Un mur cassé pendant la partie reste noté comme un mur.
- Certains plans n'ont pas de nom : l'API publique s'arrête à la carte 1356.

## Murs, eau et buissons

| Cases justes | Lecture seule (lot 3) | Avec la carte reconnue |
|---|---|---|
| Vidéo a, toutes les cases | 999 sur 1082 | 1069 sur 1082 |
| Vidéo b, toutes les cases | 1311 sur 1389 | 1384 sur 1389 |
| Vidéos a et b, murs et obstacles | 142 sur 252 | **250 sur 252** |
| Vidéos a et b, eau | 82 sur 125 | 125 sur 125 |

Compter les places de caisses comme du sol a été décidé en regardant ces vidéos : sans ce choix, a et b seraient à 97,8 et 98,6 %.

### Lecture case par case, quand la carte est inconnue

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

## Trois contre trois

Le système suit maintenant les alliés, lit les portraits du haut (qui est éliminé) et les manches. Vidéo e, jamais regardée avant : 25 images annotées à l'œil, code gelé, une seule analyse.

| Vidéo e, à l'aveugle | Résultat |
|---|---|
| Manches | 2 à 0, juste |
| Éliminations | 6 pour, 1 contre, juste |
| Alliés trouvés | 47 sur 48 |
| Ennemis trouvés | 11 sur 13 |
| Joueur trouvé | **12 sur 17** : perdu quand un allié ou sa visée passe sur sa barre |
| Points de vie, joueur en vie | 38 sur 45 |
| Points de vie, après l'élimination | **13 sur 25** : l'image devient bleutée |
| Unités inventées | 7 |

Trois annotations de points de vie ont été revues après agrandissement (deux corrigées, une écartée). Les tirs en 3 contre 3 ne sont pas mesurés, et beaucoup de fausses détections restent.

## Brawl Ball, Razzia de gemmes et Braquage

Dans ces modes on revient en jeu, et il n'y a pas de portraits en haut de l'écran. Ils sont reconnus au score, bleu en haut à gauche et rouge en haut à droite. Trois vidéos TikTok, 29 images annotées à l'œil :

| | h, Brawl Ball | i, Razzia de gemmes | j, Braquage |
|---|---|---|---|
| Hauteur du jeu dans la vidéo | 431 pixels | 268 pixels | 535 pixels |
| Joueur, à l'aveugle puis corrigé | 7 puis 7 sur 9 | 0 puis 8 sur 9 | 6 puis 7 sur 8 |
| Alliés | 0 puis 16 sur 17 | 0 puis 9 sur 16 | 0 puis 13 sur 13 |
| Ennemis | 1 puis 10 sur 18 | 0 puis 8 sur 12 | 11 puis 12 sur 12 |
| Points de vie | 5 puis 22 sur 39 | 0 puis 4 sur 25 | 16 puis 29 sur 32 |
| Unités inventées | 1 puis 1 | 3 puis 5 | 4 puis 7 |

- Les seuils ont été réglés sur h et i. j n'a pas servi à les choisir, mais ses résultats ont été vus en chemin : **les chiffres « corrigés » ne sont pas des mesures à l'aveugle.**
- La netteté compte plus que le mode : une vidéo verticale où le jeu n'occupe qu'une bande rend les points de vie illisibles.
- Le ballon n'est pas encore repéré. Les tirs n'ont pas été mesurés dans ces modes.

### Ennemis, alliés et joueur : le lot 6

Le tableau ci-dessus date du lot 4. Depuis, dans les modes à deux équipes, un petit réseau (`lecteur_barre.onnx`, 310 Ko) regarde l'étiquette entière, pseudo, nombre et barre, et dit : rien, ennemi, allié ou moi. Il remplace des seuils de couleur que le sable orange et les toits rouges de Brawl Ball mettaient en défaut. L'analyse du mode Survivant n'a pas changé d'un chiffre.

**Brawl Ball (vidéo h)**, analyse complète. Le réseau n'a jamais appris sur cette vidéo. Les images de contrôle ont été annotées avant tout réglage et essayées une fois le détecteur figé :

| | Réglage, 9 images | Contrôle, 15 images |
|---|---|---|
| Ennemis | 10 puis 17 sur 18 | 16 puis **23 sur 23** |
| Alliés | 16 puis 16 sur 17 | 23 puis **26 sur 26** |
| Joueur | 7 puis 7 sur 9 | 9 puis **8 sur 12** |
| Points de vie | 22 puis 27 sur 39 | 34 puis 38 sur 58 |
| Unités inventées | 1 puis 3 | 8 puis 9 |

Autres modes à deux équipes. **Ce n'est pas un contrôle à l'aveugle** : le réseau a appris sur ces vidéos, en évitant seulement la demi-seconde autour des images annotées.

| | i, Razzia de gemmes | j, Braquage | e, Hors-jeu |
|---|---|---|---|
| Ennemis | 8 puis 11 sur 12 | 12 puis 12 sur 12 | 11 puis 11 sur 13 |
| Alliés | 9 puis 15 sur 16 | 13 puis 13 sur 13 | 47 puis 48 sur 48 |
| Joueur | 8 puis 9 sur 9 | 7 puis 8 sur 8 | 13 puis 16 sur 17 |
| Points de vie | 4 puis 5 sur 25 | 29 puis 30 sur 32 | 53 puis 52 sur 70 |
| Unités inventées | 5 puis 4 | 7 puis 7 | 8 puis 5 |

- Une image isolée, sans l'aide du suivi, donne 19 ennemis sur 23 au contrôle (13 avant). Manqués : un sous la barre du haut, un sur une zone rouge, un dont la barre blanchit, un dans des éclats.
- **Une seule vidéo de Brawl Ball** : le contrôle porte sur d'autres instants de la même partie. 23 sur 23 veut dire « au moins 86 % » à 95 % de confiance, sur cette vidéo.
- **Le joueur reste le point faible** : perdu quand une bulle, un faisceau blanc ou un éclair de dégâts recouvre sa barre. La plupart des unités inventées sont le joueur mal placé.

### Score, gemmes et coffres

`score.py` reconnaît trois présentations à leur forme : un nombre sur un bandeau (Brawl Ball), un hexagone violet et sa barre (Razzia), une barre avec un pourcentage (Braquage). Le bilan donne les buts, les gemmes perdues, le passage à 10 gemmes et les assauts sur les coffres. La vidéo annotée affiche le score.

| | Images de réglage | Images de contrôle, tirées au hasard | Illisibles | Faux |
|---|---|---|---|---|
| h, Brawl Ball | 29 sur 30 | **40 sur 40** | 0 | 0 |
| i, Razzia de gemmes | 36 sur 36 | **39 sur 40** | 1 | 0 |
| j, Braquage, à 1 % près | 37 sur 40 | 37 sur 40, puis **31 sur 32** sur des images neuves après une retouche | 3, puis 1 | 0 |

Les colonnes « Illisibles » et « Faux » portent sur les images de contrôle, relevées à l'œil avant de lire la réponse. Pour refaire la mesure : `python mesurer.py --scores dossier-des-videos`.

- **Une seule vidéo par mode** : le contrôle porte sur d'autres instants des mêmes vidéos, pas sur une vidéo nouvelle. Un autre téléphone ou un autre habillage du score peut changer le résultat.
- Quand la barre clignote en blanc après un coup, la valeur est notée illisible, et la dernière valeur sûre reste affichée.
- Pour les gemmes, le nombre et la longueur de la barre doivent être d'accord. À partir de 10, seul le nombre compte.
- Si le score redescend, le bilan suppose que la vidéo enchaîne sur une autre partie. Le vainqueur n'est jamais déduit.
- Prime, Zone réservée et Brawl Hockey n'ont pas été essayés : si leur affichage n'est pas reconnu, le bilan le dit.
- En Braquage, une piste dont presque toutes les lectures dépassent 15 000 points de vie est notée « coffre-fort » et non plus joueur. Sur la vidéo j, 7 pistes ont été corrigées ; il en reste au moins une où le suivi passe du coffre à un joueur.
- Vidéo annotée : le bandeau des éliminations est flouté des deux côtés, mais le pseudo d'une unité non détectée reste visible.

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

- Onze vidéos lues, peu d'images annotées. Rien ne prouve encore que cela marche sur toutes les cartes et tous les modes.
- La place du bouton du Super et la perspective sont mesurées sur la première vidéo.
- Barre du joueur bleue : non gérée.
- Quand un ennemi est collé au joueur, un nombre peut cacher l'autre et la vie être mal lue un instant.
- Les zones au sol des ennemis ne sont pas reconnues comme des attaques.
- Sur une carte absente du catalogue, les petits obstacles ne sont presque jamais reconnus.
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
| `cartes.py`, `cartes.json.gz`, `cartes_noms.json` | reconnaît la carte dans le catalogue |
| `catalogue.py`, `catalogue.csv`, `CARTES.md` | décrit chaque carte, par mode |
| `analyser.py` | enchaîne le tout |
| `partie.py`, `analyser-ma-partie.bat` | une vidéo donne un bilan en français |
| `machine.py` | s'adapte à la mémoire libre |
| `lecteur_vie.onnx` | petit réseau qui lit les points de vie |
| `lecteur_barre.onnx` | petit réseau qui reconnaît l'étiquette d'un joueur et son camp, dans les modes à deux équipes |
| `lecteur_terrain.onnx` | petit réseau qui reconnaît la nature d'une case |
| `apprentissage/` | entraînement de ces réseaux, inutile pour analyser |
| `mesurer.py` | compare à la vérité annotée |
| `rapport.py` | vidéo annotée, pseudos brouillés |
| `verite/` | annotations faites à l'œil, sans pseudo |
| `police/` | Lilita One, licence libre OFL, sert à reconnaître les chiffres |

Les vidéos et le dossier `sorties/` ne vont jamais sur GitHub.

Les plans viennent des images de [Brawlify/CDN](https://github.com/Brawlify/CDN), les noms de l'[API publique de Brawlify](https://api.brawlapi.com/v1/maps). Ce contenu n'est pas officiel et n'est pas approuvé par Supercell ; voir la [politique de contenu de fans](https://supercell.com/en/fan-content-policy/).

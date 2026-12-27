# Vision d'ARENA AI : prototype, lot 1

Lit l'enregistrement d'écran d'une partie **déjà jouée** et en tire ce que le cerveau devra savoir : qui est où, avec combien de points de vie, qui tire, où en est la partie. Le programme ne touche ni au jeu ni au téléphone, et n'envoie rien sur Internet.

## Utilisation

Il faut Python 3.11 ou plus, et ffmpeg pour la vidéo annotée.

```
pip install -r vision/requirements.txt
cd vision
python3 analyser.py ma-video.mp4 --debut 8.2 --fin 54 --nom partie-1
python3 rapport.py ma-video.mp4 --nom partie-1
python3 mesurer.py sorties/partie-1/analyse.json
python3 -m pytest tests
```

Commencer l'enregistrement **avant l'écran de chargement** : c'est lui qui dit quel joueur a quel Brawler. `--debut` et `--fin` sont les secondes où la partie commence et finit.

## Résultats sur la première partie (Survivant solo, Shelly)

23 images annotées à l'œil avant de voir ce que le système y trouvait, et jamais utilisées pour régler. Avec si peu d'images, la vraie valeur est dans l'intervalle, pas forcément au chiffre exact.

| Élément | Juste | Score | Intervalle à 95 % |
|---|---|---|---|
| Joueur trouvé | 22 sur 23 | 95,7 % | 79 à 99 % |
| Ennemis trouvés | 16 sur 17 | 94,1 % | 73 à 99 % |
| Caisses trouvées | 11 sur 11 | 100 % | 74 à 100 % |
| Points de vie exacts | 45 sur 47 | 95,7 % | 86 à 99 % |
| Cubes | 33 sur 36 | 91,7 % | 78 à 97 % |
| Brawlers restants | 23 sur 23 | 100 % | 86 à 100 % |
| Munitions | 16 sur 16 | 100 % | 81 à 100 % |
| Super prêt ou non | 22 sur 23 | 95,7 % | 79 à 99 % |
| Unités inventées | 0 | | |

Position : écart médian de 0,09 case, 90 % des positions à moins de 0,21 case.

Une première série aveugle, avant corrections, donnait 86,7 % pour les ennemis, 80 % pour les caisses et 86,7 % pour les points de vie. Ses images ont ensuite servi à corriger : elles ne comptent plus comme preuve.

**Tirs.** Mesurés sur des passages qui ont servi au réglage, donc chiffres optimistes :

- attaques du joueur, déduites des munitions et du Super : 15 sur 16, aucune inventée ; 4 sur 4 dans deux autres passages vérifiés ensuite ;
- projectiles vus en vol : 11 sur 16, plus 2 faux ;
- projectiles ennemis seuls : 2 sur 6. **Insuffisant pour apprendre à esquiver.**

## Limites

- Une seule partie, une seule carte, un seul mode, un seul téléphone. Rien ne prouve encore que cela marche ailleurs.
- La place du bouton du Super et la perspective sont mesurées sur cette vidéo.
- Les tirs sont reconnus à leur couleur, bleue pour le joueur et rouge pour les ennemis. À vérifier avec d'autres Brawlers.
- Les attaques au corps à corps et les zones au sol des ennemis ne sont pas reconnues comme des attaques.
- Les murs, l'eau et les buissons ne sont pas encore lus.
- 14 images traitées par seconde sur 4 cœurs, pour 30 à lire : bien pour une analyse après la partie, trop lent pour du direct.

## Fichiers

| Fichier | Rôle |
|---|---|
| `extraire.py` | ouvre et redresse la vidéo |
| `detecter.py` | trouve les barres de vie, donc les unités |
| `interface.py` | lit les nombres, les noms, les munitions, le Super, le compteur |
| `suivre.py` | annule le mouvement de la caméra, suit chaque unité, corrige les lectures isolées fausses |
| `tirs.py` | projectiles et attaques |
| `analyser.py` | enchaîne le tout |
| `mesurer.py` | compare à la vérité annotée |
| `rapport.py` | vidéo annotée, pseudos brouillés |
| `verite/` | annotations faites à l'œil, sans pseudo |
| `police/` | Lilita One, licence libre OFL, sert à reconnaître les chiffres |

Les vidéos et le dossier `sorties/` ne vont jamais sur GitHub.

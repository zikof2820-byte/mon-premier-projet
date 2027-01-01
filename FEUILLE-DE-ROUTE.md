# ARENA AI : bilan global et feuille de route

28 décembre 2026. État vérifié dans le code et les mesures, détaillé dans [STATUS.md](STATUS.md).

**But :** une IA qui comprend une partie de Brawl Stars comme un très bon joueur, et qui l'explique. Pour les parties en ligne : analyse et conseil après la partie, aucune commande envoyée au jeu.

## 1. Où en est-on, sans enjoliver

- **ARENA AI voit assez bien une partie filmée.** C'est la partie la plus avancée.
- **Elle ne comprend pas encore ce qu'elle voit.** Aucun programme ne juge aujourd'hui si une décision était bonne dans une vraie partie.
- **Elle ne maîtrise aucun vrai Brawler.** La V2 joue bien, mais avec six combattants inventés, dans un simulateur. Ses victoires ne disent rien sur Piper ou Bull.
- **Le niveau professionnel n'est pas démontré**, et rien ne permet encore de le mesurer.

« **Fait** » : mesuré sur des images ou parties qui n'ont pas servi aux réglages. « **Expérimental** » : marche, mais peu testé ou encore trop d'erreurs. « **À construire** » : n'existe pas.

### Vision

| Élément | État | Ce qui manque |
|---|---|---|
| Ennemis et alliés | Fait en Hors-jeu et Survivant, expérimental ailleurs | Brawl Ball mesuré sur une seule partie. À confirmer sur des parties nouvelles |
| Ton personnage | Expérimental | Perdu sous un faisceau ou un éclair : 8 fois sur 12 en Brawl Ball |
| Points de vie | Expérimental | 38 sur 58 en Brawl Ball ; faux quand l'image est bleutée ou la barre blanche |
| Quel Brawler joue qui | Expérimental | Lu seulement sur l'écran de chargement. Sans lui : « inconnu ». Aucune reconnaissance par l'apparence |
| Tes tirs, coups reçus | Fait, sur peu de vidéos | Non mesuré dans les modes à deux équipes |
| Tirs ennemis en vol | Expérimental, faible | 4 sur 6 en réglage, 0 sur 1 à l'aveugle |
| Déplacements | Expérimental | Suivis en position ; pas de vitesse ni de trajectoire vérifiées |
| Munitions, Super prêt | Expérimental | Les tiens seulement. Ceux des ennemis devront être estimés |
| Gadget, hypercharge, effets (ralenti, étourdi, invisible) | À construire | |
| Carte, murs, eau, buissons | Fait si la carte est reconnue | 8 cartes vérifiées en vidéo sur 1155 plans |
| Murs indestructibles | Expérimental | Lus sur le dessin de la carte, pas vérifiés en jeu |
| Murs cassés en cours de partie | À construire | Premier essai retiré : que de fausses alertes |
| Score, gemmes au compteur, coffres, manches | Fait | Une vidéo par mode |
| Ballon, gemmes au sol, zone, étoiles, palet, nuage du Survivant | À construire | Indispensables pour juger les objectifs |

### Brawlers

| Élément | État | Ce qui manque |
|---|---|---|
| Vie, vitesse, portée, dégâts, recharge | Expérimental, 108 sur 111 | 56 ont un chiffre où deux sources se contredisent. Rey, Ruby et Thunder Frogs manquent |
| Attaque, Super, 2 gadgets, 2 pouvoirs star, hypercharge | Expérimental | Noms et mécaniques de 108 Brawlers. Étiquettes tirées des descriptions : 10 sur 40 fausses ou incomplètes au contrôle |
| Distance de tir, duels | Expérimental | Calcul simple : ignore soins, gadgets, esquive et murs |
| Plan de jeu propre au Brawler | Expérimental | **12 écrits sur 111**, aucun vérifié |
| Quelle capacité choisir, et quand l'utiliser | À construire | |
| Contres et associations entre Brawlers | Expérimental | Par rôle seulement, règles écrites à la main |
| Équipements (gears), effet du niveau | À construire | |
| Brawlers essayés en simulation, ou vérifiés en vraie partie | À construire | **0 sur 111** |

Le détail par Brawler est dans [savoir/MAITRISE.md](savoir/MAITRISE.md), avec une échelle de 0 à 5. Personne n'y dépasse 3.

### Stratégie

| Élément | État | Ce qui manque |
|---|---|---|
| Esquive, visée anticipée, repli, gestion des munitions | Fait en simulateur (V2) | Jamais relié à une vraie partie |
| Coopération, protection des alliés | Expérimental | Présent dans la V2, aucun gain mesuré |
| Adaptation à l'adversaire | Expérimental | Présent dans la V2, aucun gain mesuré |
| Jouer un lanceur | Expérimental, faible | 8 % de tirs réussis contre une IA qui esquive |
| Relier ce que la vision voit au cerveau | À construire | La V2 perd son avantage avec une vue imparfaite : il faut une V3 |
| Juger une décision dans une vraie partie | À construire | **Le cœur du projet** |

### Modes

| Mode | Simulateur | Lecture vidéo | Stratégie |
|---|---|---|---|
| Brawl Ball | Oui | Score, joueurs. Pas le ballon | Quatre conseils généraux. Passes, passes longues au Super, tirs avec rebond, défense : à construire pour le vrai jeu |
| Razzia de gemmes | Oui | Compteur, joueurs. Pas les gemmes ni le porteur | Quatre conseils généraux |
| Braquage | Oui | Coffres, joueurs | Trois conseils généraux |
| Hors-jeu | Oui | Manches, éliminations, joueurs | Trois conseils généraux |
| Survivant solo | Oui | Joueurs, restants, cubes. Pas le nuage | Quatre conseils généraux |
| Survivant duo et trio | Non | Jamais essayé | À construire |
| Prime, Zone réservée, Brawl Hockey, Wipeout, Duels | Non | Jamais essayé | À construire |
| Versions 5 contre 5 et 2 contre 2 | Non | Jamais essayé | À construire, dérivées des précédentes |
| Modes d'événement (une quarantaine) | Non | Jamais essayé | Règles seulement, quand ils reviennent |

### Fiabilité

| Élément | État | Ce qui manque |
|---|---|---|
| Tests automatiques, y compris sous Windows | Fait | |
| Vitesse sur ton PC | À construire | Jamais mesurée sur ta machine |
| Application sur un vrai iPhone | À construire | Testée seulement dans un navigateur d'ordinateur |
| Parties scellées, jamais regardées avant l'examen | À construire | Il faut des vidéos nouvelles |
| Mesure du niveau stratégique | À construire | Voir l'étape 6 |

## 2. Les étapes, dans l'ordre

**Priorité 1** = sans elle, le reste ne sert à rien. Tout nouveau développement se fait à côté de la V2, dans `savoir/`, `vision/` et plus tard une V3 séparée.

| | Étape | Priorité | Dépend de | Terminée quand |
|---|---|---|---|---|
| 1 | **Chiffres et capacités de tous les Brawlers**, relançable à chaque mise à jour | 1, **commencée** | rien ; tes captures pour trancher | aucun chiffre contradictoire |
| 2 | **Un plan de jeu par Brawler** : placement, moment du Super, choix des capacités, erreurs à éviter ; par rôle, puis par mode | 1, **commencée (12)** | 1 | 111 plans, avec sources, relus |
| 3 | **Voir les objectifs** : ballon, gemmes au sol et porteur, zone, étoiles, nuage | 1 | tes vidéos pour Prime, Zone réservée, Hockey | mesuré sur une partie nouvelle, par mode |
| 4 | **Mieux te suivre toi** en équipe, lire la vie sous les effets | 1 | rien | au moins 90 % sur une partie nouvelle |
| 5 | **Reconstituer la partie** : pour chaque instant, qui est où, avec quoi, qui domine, quel objectif | 1 | 3, 4 | rejouable en plan vu de dessus |
| 6 | **Juger les décisions** : entrée trop tôt, Super gâché, mauvaise distance, objectif abandonné, allié laissé seul | 1 | 1, 2, 5 | d'accord avec de bons joueurs sur des moments jamais vus |
| 7 | **Reconnaître les Brawlers à l'image**, sans écran de chargement | 2 | vidéos variées | mesuré sur des parties nouvelles |
| 8 | **Contres et associations** Brawler contre Brawler, selon carte et mode | 2 | 1, 2 | meilleur que les règles par rôle, sur des résultats réels |
| 9 | **Brawl Ball avancé** : passe, passe longue au Super, tir avec rebond, ouvrir le but, protéger le porteur | 2 | 3, 5 | occasions repérées dans tes parties |
| 10 | **Autres modes**, avec leur stratégie propre | 2 | 3, 5 | un mode à la fois, mesuré |
| 11 | **Simulateur étendu** : mécaniques réelles (saut, ralenti, tourelle, mur cassé, soin) sur des combattants inventés | 2 | 1 | chaque mécanique testée |
| 12 | **Cerveau V3**, entraîné avec une vue imparfaite et ces mécaniques, face à la V2 | 2 | 5, 11 | bat la V2 dans des essais reproductibles |
| 13 | **Tirs ennemis, effets, murs cassés** | 2 | vidéos | mesuré à l'aveugle |
| 14 | **Statistiques de tes parties** : par Brawler, carte et mode, progrès dans le temps | 3 | clé d'API ou vidéos | affichées dans l'application |
| 15 | **Application** : bilan, fiches et conseils sur l'iPhone | 3 | 6 | essayée sur ton iPhone |

**Pourquoi le simulateur n'est pas en tête :** il apprend des principes (distance, esquive, abri), pas le vrai jeu. Les règles de Supercell interdisent aussi de refaire un jeu avec leurs personnages : il gardera donc des combattants inventés.

**Comment mesurer un « très haut niveau » (étape 6) :** réunir des moments tirés de vraies parties, demander à de très bons joueurs ce qu'ils feraient, puis compter combien de fois ARENA AI est d'accord, sur des moments qu'elle n'a jamais vus. Sans ces avis, aucun pourcentage de « niveau pro » ne sera annoncé.

## 3. Tout ce dont j'ai besoin de toi, en une fois

Rien n'est bloquant pour les étapes 1, 2, 4 et 11. L'ordre ci-dessous est celui de l'utilité.

### A. Une vidéo de tes fiches de Brawlers (environ 10 minutes)
Un enregistrement d'écran dans le jeu, sans partie : ouvre la page d'un Brawler, laisse deux secondes ses **points de vie, dégâts d'attaque et de Super**, et son **niveau** visible, puis passe au suivant. Même ceux que tu n'as pas, si le jeu les montre.

- **D'abord :** Rey, Ruby, Thunder Frogs, puis Amber, Bolt, Byron, Cosmo, Damian, Eve, Glowy, Hank, Jacky, Lumi, Melodie, Najia, Shade, Willow.
- **Ensuite, chiffres à trancher :** 8-Bit, Alli, Belle, Bo, Bonnie, Carl, Chuck, Clancy, Crow, Draco, Edgar, Fang, Finx, Gale, Gigi, Gray, Griff, Grom, Jae-Yong, Janet, Juju, Kaze, Kenji, Leon, Maisie, Meg, Moe, Nani, Nori, Otis, Pam, Penny, Pierce, Piper, R-T, Rosa, Shelly, Sirius, Sprout, Squeak, Starr Nova, Vince, Wendy, Ziggy.

### B. Des parties filmées
Réglages : iPhone à l'horizontale, enregistrement d'écran, **de l'écran de chargement jusqu'à l'écran de résultat**, sans montage ni texte ajouté. Défaites comprises : elles apprennent plus que les victoires.

- **Deux parties par mode**, sur deux cartes différentes : Brawl Ball, Razzia, Braquage, Hors-jeu, Prime, Zone réservée, Brawl Hockey, Wipeout, Duels, Survivant solo, duo, trio.
- La **première** sert à développer. Je mets la **seconde de côté sans la regarder**, pour l'examen final. Écris « examen » dans le message qui l'accompagne.
- **Varie les Brawlers** : un par rôle (tank, assassin, lanceur, tireur d'élite, soutien, contrôleur, dégâts), dont Piper et un tank.
- Commence par **Brawl Ball, Prime et Zone réservée** : ce sont les plus utiles.
- Pas besoin de filmer chaque carte.

### C. Quelques captures d'écran
- L'écran de choix des modes, avec les cartes du jour.
- Le nom de la carte n° 1390, si tu la retrouves (carte d'une de tes parties de Hors-jeu).
- Ta collection de Brawlers, avec les niveaux, si tu ne fais pas le point E.

### D. Un essai sur ton PC
1. Glisse une vidéo sur `vision/analyser-ma-partie.bat`.
2. Envoie-moi le fichier `bilan.txt` et la ligne « Calcul : … images par seconde ».
3. Sur l'iPhone, ouvre l'application si elle est installée et envoie une capture du test de vitesse.

### E. Ton compte, en lecture seule (facultatif)
Une clé gratuite sur [developer.brawlstars.com](https://developer.brawlstars.com) donne tes derniers combats : mode, carte, équipes, résultat. **Ne m'envoie jamais la clé ici** : elle reste dans un fichier sur ton PC. Ne me donne jamais ton mot de passe ni ton identifiant Supercell.

### F. Ton avis de joueur
- Tes trois Brawlers préférés, tes modes préférés, tes trophées ou ton rang.
- Pour trois de tes parties : deux moments où tu penses avoir mal joué, et deux où tu as bien joué, avec la minute.
- Connais-tu un très bon joueur prêt à relire les plans et à donner son avis sur une trentaine de moments ? C'est la seule façon honnête de mesurer un niveau élevé.

### G. Une décision
Les nouveaux chiffres viennent de tables du jeu republiées par [Brawlify](https://brawlify.com), un site de fans. Ce n'est pas une source officielle. Je n'en garde que des nombres, des noms et des étiquettes. Si tu préfères t'en passer, dis-le : je reviendrai aux chiffres lus sur tes captures.

## 4. Ce que je fais sans toi

- Écrire les 99 plans de jeu restants, en recoupant plusieurs guides, et les corriger à chaque mise à jour.
- Vérifier et étendre les capacités, les contres et les associations.
- Écrire les règles et la stratégie de chaque mode.
- Mieux suivre ton personnage, repérer le ballon et les gemmes, sur les vidéos déjà reçues.
- Reconstituer une partie vue de dessus et construire le juge de décisions.
- Étendre le simulateur, entraîner la V3 et la comparer à la V2.
- Tester, mesurer, documenter, et signaler ce qui échoue.

## 5. Ce que je ne peux pas promettre

- **Un niveau professionnel :** c'est un but à mesurer, pas un résultat garanti.
- **Tout voir :** un ennemi caché dans un buisson ou hors de l'écran n'est pas dans la vidéo. Le conseil devra le dire.
- **Des chiffres toujours à jour :** le jeu change souvent. L'outil de mise à jour montre ce qui a changé, mais dépend d'un site que je ne contrôle pas.
- **Jouer à ta place en ligne :** les [règles de Supercell](https://supercell.com/en/safe-and-fair-play/) l'interdisent. Le projet reste sur l'analyse et le conseil.

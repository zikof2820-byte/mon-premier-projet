# ARENA AI : document de conception

Date : 2026-12-27. Révision 3. Développement lancé à la demande de l'utilisateur ; état réel dans `STATUS.md`.

Déjà validés par l'utilisateur : combattants originaux dans le simulateur, app web installable sur iPhone.

## 1. But

1. Une IA qui joue seule, vite et intelligemment, dans un simulateur indépendant, avec des progrès mesurés.
2. Une app utilisable sur iPhone qui conseille et analyse pour Brawl Stars, sans jamais agir sur le jeu.

**À éviter absolument :** une démo visuelle présentée comme une IA ; un « niveau pro » annoncé sans mesure ; tout ce qui mettrait le compte en danger.

**Hors périmètre :** contrôler le vrai jeu, lire l'écran pendant une partie, demander des identifiants Supercell, vendre l'app.

## 2. Contraintes

### Règles de Supercell (consultées le 2026-12-27)

| Règle | Effet sur le projet |
|---|---|
| Bots, scripts et automatisation du jeu interdits, bannissement définitif ([Safe and Fair Play](https://supercell.com/en/safe-and-fair-play/), [conditions](https://supercell.com/en/terms-of-service/)) | L'IA autonome n'existe que dans le simulateur. |
| Interdit de créer des jeux à partir des personnages Supercell, même gratuits ([Fan Content Policy](https://supercell.com/en/fan-content-policy/)) | Le simulateur a ses propres combattants, cartes, noms et visuels. |
| Guides et apps de guide non commerciaux normalement permis (même politique) | La partie conseil peut nommer les vrais Brawlers. Gratuite, sans logo ni image Supercell, avec mention « non officiel ». |
| Aide pendant la sélection en Classé : aucune règle explicite trouvée | Saisie manuelle seulement. Point à faire confirmer par le support Supercell avant un usage en Classé. |

**Conséquence :** les résultats du simulateur ne disent rien de direct sur un vrai Brawler. Le conseil de sélection s'appuie sur la base de connaissances, pas sur les victoires en simulation.

### Matériel

- Utilisateur : un PC et un iPhone, pas de Mac. Donc une app web installable (PWA), pas d'app native.
- Développement : Linux, 4 cœurs, 15 Go de RAM, pas de GPU. Donc de petits réseaux de neurones.
- API officielle : nécessite une clé, que des sources tierces disent liée à une adresse IP. À confirmer sur le portail développeur, tout comme les champs exacts renvoyés.

## 3. Approches envisagées

| Approche | Avantage | Inconvénient |
|---|---|---|
| **A. Moteur Rust, compilé aussi en WebAssembly (retenue)** | Rapide ; même code à l'entraînement et sur iPhone | Compilation plus lourde |
| B. Tout en TypeScript | Plus simple | Trop lent pour simuler en masse |
| C. Tout en Python | Outils d'apprentissage directs | Lent, et moteur à réécrire pour l'iPhone |

Pour l'IA : règles et planification d'abord, apprentissage ensuite, gardé uniquement s'il bat la version précédente. Le tout-apprentissage demande trop de calcul ; des règles seules ne progressent pas.

L'app web découle de l'absence de Mac. L'utilisateur l'a validée. Le choix de Rust et de l'IA hybride reste à valider avec ce document.

## 4. Architecture

```
crates/arena-sim     simulateur : physique, combat, cartes, modes. Aucune dépendance vers l'IA
crates/arena-ai      perception, prédiction, décision, actions     -> arena-sim
crates/arena-eval    tournois, mesures, rapports                   -> arena-sim, arena-ai
crates/arena-wasm    pont vers le navigateur (lot 6)               -> arena-sim, arena-ai
training/            Python, apprentissage (lot 5)                 -> arena-sim
data/sim/            combattants et cartes originaux
data/brawlstars/     base de connaissances réelle, sourcée (lot 4)
draft/               conseil de sélection (lot 4)                  -> data/brawlstars
app/                 app web (lot 6)
vision/              analyse de vidéos (lot 7)
STATUS.md            état de chaque fonctionnalité
```

`data/sim` et `data/brawlstars` ne se mélangent jamais.

**Contrat central :** à chaque pas, le simulateur donne une `Observation` à chaque agent et reçoit une `Action` (direction, tir éventuel, Super, gadget). L'IA n'a jamais accès à l'état complet : pas d'ennemi caché dans un buisson, ni de munitions adverses. Elle ne peut les estimer que par ce qu'elle a vu.

**Contrat d'un mode :** chaque mode est un module séparé qui définit ses objets (gemme, ballon, coffre), ses règles de score et de fin, sa réapparition, et ses objectifs notés pour l'IA. Déplacement, esquive, visée et gestion des ressources sont communs. Test de l'architecture : ajouter Brawl Ball au lot 3 ne doit pas obliger à réécrire l'esquive, la visée ou la physique.

## 5. Lot 1 : simulateur

- 30 pas par seconde. Même graine et mêmes actions = même partie, vérifié par empreinte de l'état.
- Cartes en grille : sol, mur, buisson, eau. Murs bloquants pour tous et pour les tirs ; eau bloquante pour les déplacements seulement.
- Vie, régénération après une pause sans combat, 3 munitions rechargées, Super chargé par les dégâts infligés, un gadget à usages limités.
- Projectiles avec vitesse, portée, largeur et dispersion ; tirs en cloche passant les murs ; attaques au contact.
- Six combattants originaux : tank, assassin, tireur d'élite, lanceur, soutien, polyvalent.
- **Survivant solo** (10 joueurs) : caisses, cubes de pouvoir, zone qui rétrécit, classement final.
- **Razzia de gemmes** (3 contre 3) : mine centrale, gemmes perdues à la mort, 10 gemmes et compte à rebours, réapparition.
- Une partie a toujours une durée maximale et un résultat défini.
- Données invalides (vie négative, carte sans point de départ) refusées au chargement avec un message clair.

## 6. Lot 2 : IA de combat

1. **Perception :** retard de réaction réglable (0, 100, 200 ms ; 200 par défaut). Mémoire des ennemis perdus de vue.
2. **Prédiction :** trajectoire des tirs, position probable des ennemis, estimation de leurs munitions et de leur Super.
3. **Carte de danger :** risque de chaque position proche, selon les tirs en vol et les portées ennemies.
4. **Intention :** attaquer, harceler, se replier, ramasser, tenir une zone, protéger. Notée selon la vie, les munitions, le rapport de force et l'objectif du mode.
5. **Exécution :** chemin, esquive, visée anticipée, tir seulement si la chance de toucher le justifie.

Une fois la partie lancée, aucune intervention humaine : l'IA contrôle seule un, plusieurs ou tous les combattants.

Chaque combattant a son profil (distance préférée, prudence, usage du Super). Chaque décision peut être expliquée : intention choisie et scores des autres.

## 7. Mesures et validation

Adversaires de référence : bot aléatoire, bot fonceur (avance et tire), bot à distance (garde sa portée, sans esquive).

| Critère des lots 1 et 2 | Seuil |
|---|---|
| Razzia, équipes de même composition, côtés inversés, contre le fonceur et le bot à distance | au moins 75 % de victoires sur 1 000 parties chacun |
| Survivant solo contre 9 bots mélangés | classement moyen de 3 ou mieux sur 1 000 parties (5,5 = hasard) |
| Tirs reçus, avec ou sans module d'esquive | au moins 25 % de moins avec |
| Tirs touchant une cible mobile, visée anticipée contre visée directe | au moins 20 % de plus avec anticipation |
| Temps de décision, 99e centile, ici en natif | moins de 1 ms |
| Reproductibilité | 100 % des parties rejouées identiques |

Le rapport donne aussi, sans seuil au départ : précision par combattant, temps passé en zone dangereuse, munitions gaspillées, dégâts infligés et subis, usage du Super.

**Précision apportée pendant le développement :** le seuil de visée est mesuré sur des cibles qui se déplacent sans attaquer. En match, les bots reculent souvent en ligne droite et l'anticipation y apporte peu (environ 7 %). Les deux chiffres sont publiés.

Résultats à 200 ms de réaction, avec intervalle de confiance à 95 %. Les graines de réglage et de validation sont distinctes. Un seuil manqué est rapporté comme manqué, jamais abaissé en silence. Le temps de décision sur iPhone sera mesuré à part, au lot 6.

« Niveau professionnel » ne sera pas affirmé : il faudrait des parties contre de bons joueurs humains dans le simulateur, possibles après le lot 6.

## 8. Lots suivants

Chaque lot aura son propre document avant d'être codé.

- **3. Modes et équipe :** Brawl Ball, Braquage, Hors-jeu, rôles, passes, profil des adversaires. Interface commune pour ajouter d'autres modes ; chaque nouveau mode doit être décrit, l'IA ne devine pas ses règles seule.
- **4. Module Brawl Stars :** voir section 9.
- **5. Apprentissage :** voir section 10.
- **6. App web iPhone :** tableau de bord, simulateur visible et jouable, sélection, statistiques, rapports.
- **7. Vision :** vidéos importées après la partie, traitées sur le PC. Demande des images annotées ; précision mesurée sur des vidéos jamais vues.

## 9. Module Brawl Stars (lot 4)

Module de conseil, séparé du simulateur. Toutes les fonctions du cahier des charges sont conservées :

- **Brawlers :** attaque, Super, gadgets, pouvoirs star, équipements, portée, rôle, forces, faiblesses. Chaque valeur a une source, une date et une version du jeu. Une valeur inconnue s'affiche « inconnue », jamais inventée. Couverture ajoutée par étapes et affichée (« X Brawlers sur Y »).
- **Cartes :** chaque carte est décrite dans notre propre grille (murs, buissons, eau, objectifs). Le module en déduit zones ouvertes, passages, positions fortes et portées favorisées. Une carte absente peut être saisie à la main.
- **Brawlers possédés :** saisie manuelle, ou tag joueur via le relais. Un Brawler non possédé n'est jamais conseillé.
- **Sélection :** note chaque Brawler possédé selon carte, mode, rôles manquants, synergies et contres. Donne trois choix avec leurs raisons, mis à jour à chaque sélection saisie.
- **Stratégie :** plan par mode (rôle, position, quand attaquer, défendre ou se replier), adapté à la carte et aux équipes.

Limite : l'app ne voit pas la partie. Pendant la sélection, l'utilisateur saisit les choix lui-même.

**Mesure :** scénarios écrits à l'avance (dont les exemples Brawl Ball et Braquage du cahier des charges), puis comparaison des conseils aux résultats réels enregistrés. Avec peu de parties, l'app affiche que les données sont insuffisantes.

## 10. Apprentissage et progrès (lot 5)

Deux progrès distincts, à ne pas confondre :

1. **L'IA du simulateur** s'entraîne contre elle-même, ses versions passées et les bots de référence. D'abord réglage automatique des paramètres, puis apprentissage par renforcement sur des parties précises de la décision.
2. **Le module Brawl Stars** s'affine avec des données réelles : mises à jour du jeu et résultats de l'utilisateur. L'entraînement du simulateur ne l'améliore pas directement, car les combattants sont différents.

**Règle de promotion :** une nouvelle version remplace l'actuelle si elle la bat sur 2 000 parties de validation, si la borne basse de l'intervalle de confiance à 95 % dépasse 50 %, et si aucun seuil de la section 7 ne régresse. Sinon elle est rejetée et l'échec est noté. Un historique des versions conserve score, date et graines. L'IA ne s'entraîne pas en continu sur l'iPhone ; elle reçoit les versions promues.

## 11. Où chaque fonction s'exécute

| Fonction | iPhone seul, hors ligne | Internet ou serveur | Ordinateur |
|---|---|---|---|
| Première installation et mises à jour | non | hébergement web HTTPS | non |
| Simulateur et IA autonome | oui | non | non |
| Jouer contre l'IA | oui | non | non |
| Sélection, cartes, compositions, stratégies | oui, données déjà téléchargées | seulement pour actualiser | non |
| Brawlers possédés, saisie manuelle | oui | non | non |
| Brawlers possédés et parties récentes par tag | non | petit relais avec clé d'API | non |
| Statistiques, historique, rapports | oui, stockés sur l'iPhone, avec export | non | non |
| Petite série de simulations | oui | non | non |
| Validation sur des milliers de parties | non prévu | non | oui |
| Entraînement | non | non | oui (PC ou machine de développement) |
| Analyse de vidéos | affichage du rapport seulement | non | oui |

À vérifier sur l'iPhone réel au lot 6 : fluidité, temps de décision, batterie et conservation des données. Tant que ce n'est pas mesuré, ces lignes décrivent l'objectif de conception.

Impossible ou exclu : lire l'écran de Brawl Stars en direct et jouer à la place de l'utilisateur.

## 12. Couverture du cahier des charges

| Sections d'origine | Lot |
|---|---|
| 1, 2, 15 : jeu autonome, vitesse, ressources | 2, puis 5 |
| 3, 4, 5 : Brawlers, sélection, cartes | 4 pour le vrai jeu ; 1 et 2 pour le simulateur |
| 6, 7, 8 : compétences communes, Survivant, Razzia | 1 et 2 |
| 9, 10, 11, 12 : Brawl Ball, Hors-jeu, Braquage, autres modes | 3 |
| 13, 14 : coordination, mémoire des adversaires | bases au 2, complet au 3 |
| 16 : vision | 7 |
| 17 : apprentissage | 5 |
| 18 : simulateur | 1, étendu au 3 |
| 19 : app iPhone | 6 |
| 20, 22, 23 : performance, évaluation, limites | tous |
| 21 : mises à jour | 4 |

## 13. Suivi

`STATUS.md` donne pour chaque fonctionnalité : non commencée, en développement, testée (tests automatiques verts) ou validée (seuil chiffré atteint, commande de mesure indiquée).

## 14. Choix laissés à la réalisation

Valeurs exactes des combattants, dessin des cartes, formules de score, bibliothèques, format des rapports.

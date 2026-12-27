# ARENA AI : document de conception

Date : 2026-12-27. Statut : **à valider**. Aucun code n'existe encore.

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

L'app web découle de l'absence de Mac. Le choix de Rust et de l'IA hybride a été proposé à l'utilisateur et reste à valider avec ce document.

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

Chaque combattant a son profil (distance préférée, prudence, usage du Super). Chaque décision peut être expliquée : intention choisie et scores des autres.

## 7. Mesures et validation

Adversaires de référence : bot aléatoire, bot fonceur (avance et tire), bot à distance (garde sa portée, sans esquive).

| Critère des lots 1 et 2 | Seuil |
|---|---|
| Razzia, équipes de même composition, côtés inversés, contre le fonceur et le bot à distance | au moins 75 % de victoires sur 1 000 parties chacun |
| Survivant solo contre 9 bots mélangés | classement moyen de 3 ou mieux sur 1 000 parties (5,5 = hasard) |
| Tirs reçus, avec ou sans module d'esquive | au moins 25 % de moins avec |
| Temps de décision, 99e centile, ici en natif | moins de 1 ms |
| Reproductibilité | 100 % des parties rejouées identiques |

Résultats à 200 ms de réaction, avec intervalle de confiance à 95 %. Les graines de réglage et de validation sont distinctes. Un seuil manqué est rapporté comme manqué, jamais abaissé en silence. Le temps de décision sur iPhone sera mesuré à part, au lot 6.

« Niveau professionnel » ne sera pas affirmé : il faudrait des parties contre de bons joueurs humains dans le simulateur, possibles après le lot 6.

## 8. Lots suivants

Chaque lot aura son propre document avant d'être codé.

- **3. Modes et équipe :** Brawl Ball, Braquage, Hors-jeu, rôles, passes, profil des adversaires. Interface commune pour ajouter d'autres modes ; chaque nouveau mode doit être décrit, l'IA ne devine pas ses règles seule.
- **4. Sélection et données :** Brawlers réels avec source, date et version pour chaque valeur ; fiches périmées signalées ; Brawlers du compte par tag joueur via un petit serveur relais, ou saisis à la main.
- **5. Apprentissage :** entraînement contre des versions passées ; un modèle remplace l'ancien seulement s'il gagne sur les graines de validation.
- **6. App web iPhone :** tableau de bord, simulateur visible et jouable, sélection, statistiques, rapports.
- **7. Vision :** vidéos importées après la partie, traitées sur le PC. Demande des images annotées ; précision mesurée sur des vidéos jamais vues.

## 9. Suivi

`STATUS.md` donne pour chaque fonctionnalité : non commencée, en développement, testée (tests automatiques verts) ou validée (seuil chiffré atteint, commande de mesure indiquée).

## 10. Choix laissés à la réalisation

Valeurs exactes des combattants, dessin des cartes, formules de score, bibliothèques, format des rapports.

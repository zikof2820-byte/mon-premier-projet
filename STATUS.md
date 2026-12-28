# État des fonctionnalités

Au 28 décembre 2026. Suite prévue : [FEUILLE-DE-ROUTE.md](FEUILLE-DE-ROUTE.md).

- **Validée** : seuil chiffré atteint, mesuré par `arena-eval bench 1000`, `compare 500`, `ablate 250`, `ladder 250` ou `draft 2000`.
- **Testée** : tests automatiques réussis, sans seuil de performance.
- **En développement** : incomplète ou jamais éprouvée.
- **Non commencée**.

| Fonctionnalité | État | Preuve ou manque |
|---|---|---|
| Simulateur déterministe, 6 combattants, 5 cartes | Validée | 200 parties sur 200 rejouées à l'identique |
| Survie solo | Validée de justesse | Rang moyen 2,87 sur 10 contre des bots (seuil 3, intervalle jusqu'à 3,03) ; 4,58 contre neuf V1 |
| Gemmes | Validée | 100 % contre les deux bots ; V2 contre V1 : 91,6 % |
| Ballon | Validée | 95,3 % et 98,8 % ; V2 contre V1 : 78,8 % |
| Coffre | Validée | 99,7 % et 99,8 % ; V2 contre V1 : 89,0 % |
| Élimination | Validée | 99,7 % et 99,9 % ; V2 contre V1 : 84,2 % |
| Esquive | Validée | Précision adverse réduite de 42 % ; la couper coûte 69 points contre la V1 |
| Visée anticipée | Validée | +42 % sur cible mobile, +9 % en match contre un bot ; la couper coûte 19 points |
| Vitesse de décision | Validée sur ordinateur | 99e centile : 25 µs. Bouton de test dans l'app pour mesurer l'iPhone |
| Super et gadgets | Validée | Les couper coûte 44 points |
| Sélection apprise (simulateur) | Validée | Recalculée avec la V2 : 62,7 % de victoires contre 47,7 % au hasard |
| Coordination d'équipe | En développement | Aucun apport prouvé : +0,8 ± 2,5 point |
| Adaptation à l'adversaire | En développement | Apprend les habitudes en cours de partie, sans apport prouvé : -1,1 ± 2,6 point |
| Trickshots au ballon | Testée | Tirs au but simulés avec rebonds ; gain non mesuré à part |
| Entraînement évolutif | Validée | 45 générations ; V2 promue à 78,1 % contre ses réglages de départ (1 177 parties) |
| Règle de promotion | Validée | A promu la V2 et rejeté une version identique |
| Apprentissage par renforcement (réseau de neurones) | Non commencée | |
| Application web au format iPhone | Testée | Parcours complet automatisé dans Chromium, hors ligne compris. Pas encore essayée dans Safari sur un iPhone réel |
| Jouer contre l'IA | Testée | Commandes tactiles simulées |
| Brawl Stars : liste et classes | Testée | 111 Brawlers. 99 classes lues sur le wiki, 12 déduites par élimination |
| Brawl Stars : portées, vie, vitesse | Testée | Vie et vitesse pour 111 Brawlers, portée pour 99, d'un site non officiel ; capacités détaillées pour 2 |
| Brawl Stars : sélection et plans de jeu | Testée | Règles de classe écrites à la main ; pas de preuve sur de vraies parties |
| Brawl Stars : cartes réelles | En développement | Cartes dessinées à la main et enregistrées ; aucune carte officielle fournie |
| Brawl Stars : import par tag joueur | En développement | Testé avec une fausse API ; jamais essayé avec une vraie clé |
| Savoir : chiffres et capacités des Brawlers | En développement | 108 sur 111. Deux sources d'accord : vie 92, vitesse 101, portée 77 sur 95, dégâts 70 sur 102 ; 56 Brawlers ont au moins un écart à trancher. Voir `savoir/README.md` |
| Savoir : plans de jeu par Brawler | En développement | 12 écrits sur 111, aucun vérifié sur de vraies parties. **Aucun Brawler n'est maîtrisé** : `savoir/MAITRISE.md` |
| Juger les décisions d'une vraie partie | Non commencée | Demande de voir les objectifs (ballon, gemmes, zone) et des avis de bons joueurs |
| Vision : Brawlers, vie, positions, compteur | En développement | Première partie, 23 images : joueur 22/23, ennemis 16/17, vie 45/47, compteur 23/23. Autres vidéos : joueur 152/160 et 139/153. Voir `vision/README.md` |
| Vision : attaques du joueur | En développement | 14 sur 16, 1 en trop, sur les passages de réglage |
| Vision : tirs ennemis en vol | En développement | 4 sur 6, aucun faux, sur les passages de réglage ; 0 sur 1 à l'aveugle : encore insuffisant pour esquiver |
| Vision : coups reçus | Testée | 8 sur 8 à l'aveugle, aucun inventé, sur une seule vidéo |
| Vision : adaptation au PC Windows modeste | En développement | Marche sous Windows chez GitHub, 2 fois plus rapide ; pas encore essayée sur le PC visé |
| Vision : sol et buissons | Testée | À l'aveugle sur deux décors nouveaux : sol 1739 sur 1743, buissons 347 sur 351 |
| Vision : reconnaissance de la carte | Testée | 8 cartes sur 8 sur de vraies vidéos, dont 3 à l'aveugle ; une (vidéo verticale) seulement après correction du cadrage. 5 modes essayés en vrai. 1038 plans sur 1155 en simulation. Voir `vision/CARTES.md` |
| Vision : murs et eau | Testée si la carte est reconnue | Murs et obstacles 250 sur 252, eau 125 sur 125 ; sans carte reconnue, murs 142 sur 252 |
| Vision : 3 contre 3 | En développement | À l'aveugle : manches et éliminations justes, alliés 47/48, ennemis 11/13, joueur 12/17. Tirs non mesurés |
| Vision : Brawl Ball, Razzia, Braquage | En développement | Brawl Ball, images de contrôle d'une seule vidéo : ennemis 23/23 (16 avant), alliés 26/26, joueur 8/12. Razzia et Braquage améliorés ou égaux, mais mesurés sur des vidéos qui ont servi à l'apprentissage. Ballon pas encore repéré |
| Vision : score, gemmes et coffres | Testée | Images de contrôle : Brawl Ball 40/40, gemmes 39/40, coffres 31/32 à 1 % près, aucun nombre faux. Une seule vidéo par mode ; Prime, Zone réservée et Brawl Hockey jamais essayés |
| Vision : murs détruits pendant la partie | Non commencée | Un essai retiré : 11 alertes, toutes fausses |
| Cerveau branché sur la vision | Non commencée | La V2 perd son avantage avec une vue imparfaite ; une V3 devra apprendre avec ces défauts |
| Niveau professionnel | Non démontré | Il faudrait affronter de bons joueurs humains |

## Faiblesses connues de la V2

- **Kaolin, le lanceur** : 8 % de tirs réussis contre une IA qui esquive, 41 % contre la même sans esquive. Il n'élimine presque jamais.
- **Adversaires plus rapides** : 60 % contre la V1 à 100 ms de réaction, 30 % à réaction immédiate.
- **Survie solo** : 4,58 de rang moyen contre neuf V1.
- **Jeu d'équipe et adaptation** : présents, mais sans apport mesurable.

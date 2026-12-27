# État des fonctionnalités

Au 27 décembre 2026.

- **Validée** : seuil chiffré atteint, mesuré par `arena-eval bench 1000` ou `arena-eval draft 2000`.
- **Testée** : tests automatiques réussis, sans seuil de performance.
- **En développement** : incomplète ou jamais éprouvée.
- **Non commencée**.

| Fonctionnalité | État | Preuve ou manque |
|---|---|---|
| Simulateur déterministe, 6 combattants, 5 cartes | Validée | 200 parties sur 200 rejouées à l'identique |
| Survie solo | Validée | Rang moyen 2,89 sur 10 (seuil 3). Marge faible : l'intervalle à 95 % va jusqu'à 3,05 |
| Gemmes | Validée | 100 % et 99,6 % de victoires contre les deux bots |
| Ballon | Validée | 82,8 % et 99,1 % |
| Coffre | Validée | 92,6 % et 98,1 % |
| Élimination | Validée | 99,6 % et 99,7 % |
| Esquive | Validée | Précision adverse réduite de 30 % |
| Visée anticipée | Validée sur cible mobile | +57 % sur des cibles qui se déplacent ; seulement +7 % en match |
| Vitesse de décision | Validée sur ordinateur | 99e centile : 23 µs. Pas encore mesurée sur un iPhone réel |
| Super et gadgets | Testée | Chaque capacité vérifiée ; la qualité d'usage n'est pas mesurée |
| Sélection apprise (simulateur) | Validée | 61,3 % de victoires contre 50,5 % au hasard, sur 2 000 situations |
| Coordination d'équipe | En développement | Rôles, passes, escorte, tir groupé présents ; apport non mesuré séparément |
| Mémoire des adversaires | En développement | Munitions et constance estimées pendant la partie ; rien n'est gardé d'une partie à l'autre |
| Trickshots | Non commencée | Tir au but en ligne directe seulement |
| Entraînement évolutif | En développement | Code écrit. Le premier entraînement a été arrêté avant son premier résultat |
| Règle de promotion | Testée | Essai court ; aucune version entraînée n'a encore été jugée |
| Apprentissage par renforcement (réseau de neurones) | Non commencée | |
| Application web au format iPhone | Testée | Parcours complet automatisé dans Chromium, hors ligne compris. Pas encore essayée dans Safari sur un iPhone réel |
| Jouer contre l'IA | Testée | Commandes tactiles simulées |
| Brawl Stars : liste et classes | Testée | 111 Brawlers. 99 classes lues sur le wiki, 12 déduites par élimination |
| Brawl Stars : portées, vie, capacités | En développement | 2 Brawlers sur 111 (Shelly, Piper) ; les autres s'affichent « inconnues » |
| Brawl Stars : sélection et plans de jeu | Testée | Règles de classe écrites à la main ; pas de preuve sur de vraies parties |
| Brawl Stars : cartes réelles | En développement | Terrain choisi ou dessiné à la main ; aucune carte officielle enregistrée |
| Brawl Stars : import par tag joueur | Non commencée | Demande une clé d'API et un serveur relais |
| Vision sur vidéos | Non commencée | |
| Niveau professionnel | Non démontré | Il faudrait affronter de bons joueurs humains |

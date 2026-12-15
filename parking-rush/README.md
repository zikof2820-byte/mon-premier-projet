# Parking Rush

Jeu de puzzle de parking (navigateur / mobile), en un seul fichier HTML.

## Fichiers
- `src/game.html` : le code du jeu (écrans, règles, dessin, sons).
- `src/assets.js` : les images (voitures, parkings, décors) et les 1000 niveaux.
- `build.py` : recolle les deux en **un seul fichier** → `dist/Parking_Rush.html`.
- `original.html` : la version de départ, gardée pour comparer.

Après une modification : `python3 build.py`, puis ouvrir `dist/Parking_Rush.html`.

## Nouveautés de cette version
- Accueil : un vrai parking se résout tout seul en direct (toucher = jouer).
- Mode **Chrono** : 3 minutes, +10 s par voiture sortie, difficulté qui monte.
- Mode **Sans faute** : sortir en 2 coups de plus que l'idéal maximum, en série.
- **Trophées** (18) avec récompenses en pièces et diamants.
- **Série de jours** sur le défi du jour (bonus qui grandit jusqu'à 7 jours).
- **Musique** douce générée par le jeu (réglable), coupée quand l'appli passe en arrière-plan.
- **Toucher rapide** : toucher une voiture la fait filer jusqu'au bout (en plus du glisser).
- Secousse de l'écran quand on cogne, barre de progression par chapitre.
- Petits écrans mieux gérés, animations réduites si le téléphone le demande.
- Noms de voitures trop proches de vraies marques renommés.

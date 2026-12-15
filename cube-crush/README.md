# Cube Crush Infini — version plus fluide

- `original.html` : le jeu reçu, sans modification.
- `tools/patch.py` : applique les retouches de fluidité et écrit `dist/Cube_Crush_Infini.html`.

Retouches (comportement du jeu inchangé) :
1. Pose d'une pièce : le rebond des blocs est relancé sans recalcul forcé de la page
   (avant : un recalcul par bloc posé), et la position du plateau est réutilisée.
2. Les 3 nouvelles pièces sont cherchées après l'affichage de la pose, en petites
   tranches de ~6 ms, au lieu d'un seul gros calcul qui figeait l'écran.
3. Toute sauvegarde ou sortie avant leur arrivée les calcule immédiatement (aucune perte).

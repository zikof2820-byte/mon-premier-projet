# Savoir : comment se joue chaque Brawler

```
python savoir/fiches.py Piper              # la fiche d'un Brawler, nom français accepté
python savoir/fiches.py Piper El Primo     # le duel, par calcul
python savoir/importer.py                  # met les chiffres à jour et dit ce qui a changé
python savoir/fiches.py --tableau          # réécrit MAITRISE.md
```

- **Chiffres** : tables du jeu republiées par l'[API publique de Brawlify](https://api.brawlapi.com/v1/brawlers), comparées à la base précédente. Contenu non officiel, ni approuvé ni sponsorisé par Supercell.
- **Mécaniques** (ralentit, saute, casse les murs…) : cherchées par mots-clés dans les descriptions françaises. Échantillon de contrôle de 40 capacités sur 644 : 30 justes et complètes, 7 incomplètes, 3 fausses. À corriger à la main avec chaque plan de jeu.
- **Calculs** : tout touche, sans soin, gadget, esquive ni mur. Le délai entre deux tirs d'affilée (0,5 s) est un ordre de grandeur.
- **Plans de jeu** (`plans.json`) : écrits à la main, 12 pour l'instant, pas encore vérifiés sur de vraies parties.

La V2 et l'application n'utilisent pas ce dossier. Le bilan d'une partie filmée ajoute les conseils du Brawler reconnu, si son plan existe.

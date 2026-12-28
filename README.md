# Studio TikTok

Système de production vidéo : recherche, scénario, images, animations, montage, contrôle, publication, analyse.

```
python -m studio init      # crée donnees/ et vérifie ffmpeg
python -m studio suite     # dit quoi faire maintenant
python -m studio statut    # où en est chaque vidéo
python -m studio -h        # toutes les commandes
python -m unittest discover -s tests -t .
```

Il faut Python 3.10+ et ffmpeg. Sous Windows : `winget install Gyan.FFmpeg`, puis `pip install -r requirements.txt`.

- [CLAUDE.md](CLAUDE.md) : la procédure suivie par Claude.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) : les modules et leurs échanges.

`donnees/` (scénarios, médias, statistiques) n'est jamais envoyé sur GitHub, car ce dépôt est public.

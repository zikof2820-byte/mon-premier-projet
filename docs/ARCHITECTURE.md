# Architecture

Claude décide et regarde ; le code mémorise, mesure et refuse ce qui ne respecte pas les règles.

```
Windsor ──► statistiques ──► recherche ──► histoire ──► medias ──► montage ──► controle ──► publication ──► Metricool
               ▲                          (prompts)   ChatGPT                                    │             │
               │                                      Gemini                                     └── relecture ┘
               └───────────────────────────── résultats de chaque vidéo ◄──────────────────────────── TikTok
```

| Module demandé | Fichier | Rôle |
|---|---|---|
| 1 Research | `recherche.py` | Note les idées sur 6 critères, exige des sources, écarte les répétitions |
| 2 Story | `histoire.py` | Valide le scénario, écrit les prompts avec la même fiche personnage partout |
| 3 Image, 4 Video | `medias.py` | Dépôt contrôlé, versions conservées, quotas, reprise |
| 5 Editing | `montage.py` | Assemblage, voix égalisées, effets, musique, textes, export 1080x1920 |
| Contrôle qualité | `controle.py` | 14 mesures automatiques et 7 avis notés |
| 6 Publishing | `publication.py` | Légende, hashtags, créneaux, étiquette IA, vérification |
| 7 Analytics | `statistiques.py` | Abonnés pour 1000 vues, rétention, rapport |
| Socle | `commun.py`, `etat.py` | Écriture atomique, journal sans secrets, suivi par vidéo |

## Reprise après interruption
L'état de chaque vidéo est dans `donnees/etat/ID.json`. Il est recalculé d'après les fichiers réellement présents.
`suite` renvoie toujours la première chose manquante : rien de terminé n'est refait. Si une scène change, le montage et le contrôle sont annulés.

## Quotas Gemini
| Situation | Réaction |
|---|---|
| Limite atteinte | Attente jusqu'à l'heure affichée (sinon 5 h), une seule reprise |
| Panne passagère | 5, 15 puis 45 min, ensuite Flow est prévenu |
| Contenu refusé | Reformulation, 3 essais au plus par scène |
| Connexion, paiement, anti-robot | Flow est prévenu, aucun nouvel essai |

Le code ne se réveille pas seul : c'est une tâche planifiée Claude qui relance la session à l'heure donnée.

## Où tourne quoi
- Images et animations : dans le navigateur du PC (comptes ChatGPT et Gemini de Flow). PC allumé, application Claude et Chrome ouverts.
- Montage, contrôle, analyse, programmation : n'importe quelle session disposant de Python et ffmpeg.
- Publication à l'heure prévue : chez Metricool, PC éteint ou non.
- iPhone : l'application Claude, pour suivre et donner des instructions.

GitHub sert à versionner le code. Les vidéos sont aussi déposées sur la branche `videos-wnley`.

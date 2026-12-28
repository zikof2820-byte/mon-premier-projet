# Procédure du studio

Objectif : des abonnés, pas seulement des vues. Deux vidéos par jour au plus ; la qualité passe avant la cadence.
Répondre à Flow en français, en messages courts. Ne jamais annoncer comme fait ce qui n'a pas été relu ou mesuré.

## À chaque réveil
1. `python -m studio suite` donne la prochaine action. La suivre, puis recommencer.
2. Avant de produire, vérifier dans les tâches planifiées et dans Metricool qu'une autre session ne fait pas déjà la même vidéo.

| `faire` | Action |
|---|---|
| `nouvelle_histoire` | Recherche, idées (`idees`), scénario (`scenario`) |
| `image` | Générer avec ChatGPT dans le navigateur du PC, regarder l'image, puis `image ID SCENE fichier` |
| `animation` | Animer avec Gemini (Omni Flash, 9:16) dans le navigateur, contrôler, puis `clip ID SCENE fichier` |
| `attendre` | Créer UNE reprise planifiée à l'heure `reprise`, puis s'arrêter |
| `prevenir_flow` | Dire à Flow ce qui bloque, puis `debloquer` quand c'est réglé |
| `reecrire_scene` | Trois refus : changer la scène |
| `montage` | `monter ID` |
| `controle` | Regarder la planche et des extraits, écrire l'avis, `controler ID --avis avis.json` |
| `programmee` | `creneaux`, `publier`, envoi à Metricool, puis relecture |

En cas d'échec Gemini : `echec ID SCENE "message exact" [--reprise 14:46]`. Ne jamais relancer en boucle.

## Recherche et histoire
- Au moins une source réelle par idée, avec le mécanisme observé. Ne jamais citer une vidéo ou un chiffre non consulté.
- Importer les statistiques (`stats`) avant de choisir. Le point faible du compte est le départ avant 3 secondes.
- Le choc est dans la première phrase. Tout personnage qui parle est dans l'image. Question au public à la fin.
- Pas de sous-titres sur les dialogues : seulement un petit titre au début et la question à la fin.
- Les clips Gemini sont générés sans musique ; elle s'ajoute au montage.

## Règles appliquées par le code (`config.json`)
- Musique forte 25 %, douce 30 %, départ à 00:00, seule la fin est coupée, ni accélérée ni bouclée.
- Exactement 5 hashtags de la liste officielle. Étiquette IA (`isAigc`) toujours activée.
- Pas de programmation sans contrôle qualité validé. L'avis exige un vrai visionnage, critère par critère.

## Publication
1. Lire `getScheduledPosts` et enregistrer la réponse dans un fichier.
2. `publier ID "2026-12-29T17:00" https://... --programmes fichier.json`
3. Envoyer le champ `info` tel quel à `createScheduledPost` (marque Metricool : celle du compte dans `config.json`).
4. Relire `getScheduledPosts`, enregistrer, `confirmer ID fichier.json`. Sans cette relecture, rien n'est programmé.
5. Après l'heure prévue, relire et confirmer à nouveau pour passer à « publiée ».

## Statistiques (Windsor, connecteur `tiktok_organic`)
Quatre lectures enregistrées en JSON, puis `stats videos.json --retention r.json --compte c.json --activite a.json` :
- vidéos : `video_id, video_create_datetime, video_caption, video_duration, video_views_count, video_new_followers, video_average_time_watched, video_full_watched_rate, video_likes, video_comments, video_shares, video_favorites`
- rétention : `video_id, video_view_retention_second, video_view_retention_percentage`
- compte : `date, total_followers_count` ; activité : `date, audience_activity_hour, audience_activity_count`

## Interdits
Achat de vues ou d'abonnés, faux commentaires, copie de vidéos, achat de crédits, saisie de mots de passe, contournement d'un test anti-robot.
Le dépôt est public : aucune clé, statistique privée ou scénario non publié dans un commit.

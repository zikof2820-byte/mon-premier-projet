# Jeu GT — règles du projet

Jeu mobile de course GT en 3D, pour l'App Store et le Play Store.
Nom provisoire : **« Jeu GT »** (le vrai nom n'est pas encore choisi).

## Façon de travailler
- On avance **étape par étape** (7 étapes). Ne faire que l'étape demandée, puis s'arrêter et attendre le retour.
- Parler en **français simple** : la personne n'est pas développeuse.
- Avant de rendre une étape : lancer le jeu, vérifier qu'il démarre sans erreur, corriger.

## Règles de contenu
- **Aucune vraie marque, voiture, logo ou circuit existant.** Tout est inventé (noms, formes, décors, livrées).
- **Canva** sert uniquement aux visuels 2D : logo, icône, fonds de menus, décorations des voitures, images des stores.
  Les voitures et circuits 3D se font **en code** ou avec des **modèles libres de droits**.
- N'utiliser Canva **que si l'étape le demande**. Si Canva n'est pas connecté à ce moment-là, le dire.
- **Une seule monnaie** dans tout le jeu.

## Technique
- TypeScript + Vite + Three.js. Capacitor sera ajouté à la fin (iPhone et Android).
- Mode **paysage**, jouable **hors connexion** (aucune ressource chargée depuis Internet).
- Objectif **60 images/seconde** sur un téléphone moyen (ombres légères, peu d'objets, géométries simples, instanciation).
- Conduite calculée à **pas fixe** (120 fois par seconde), identique sur tous les téléphones.
- Réglages enregistrés dans le stockage local (`localStorage`).

## Organisation du code (`src/`)
| Dossier | Rôle |
|---|---|
| `conduite/` | Physique de la voiture (moteur, boîte, pneus). Aucun import Three.js : testable seul. |
| `voiture/` | Modèle 3D de la voiture (inventée). |
| `circuit/` | Piste, vibreurs, herbe, décor, détection du sol. |
| `camera/` | Caméra qui suit la voiture. |
| `commandes/` | Clavier, boutons tactiles, volant à l'écran, gyroscope. |
| `interface/` | Compteur, rapport, compte-tours, panneau Réglages. |
| `reglages/` | Lecture / sauvegarde des réglages. |
| `scene/` | Ciel, lumières, ombres. |

## Commandes utiles
- `npm run dev` : lancer le jeu en local.
- `npm run build` : vérifier les types et construire la version finale dans `dist/`.
- `npm run test:conduite` : tests automatiques de la conduite (vitesse max, freinage…).

# Revendo

> ChatGPT écrit une annonce. Revendo gère ton business de revente.

Application mobile (Expo / React Native) pour les personnes qui revendent des vêtements en seconde main.

- L'appli ne se connecte **jamais** à Vinted ni à aucune autre plateforme et ne demande **aucun identifiant**.
- Tout passera par des photos, des captures d'écran et du copier-coller.
- **Mode démo** : toutes les données (24 articles, ventes, 10 colis) sont des exemples, gardés en mémoire.

## Écrans

| Onglet | Contenu |
|---|---|
| Accueil | Chiffre d'affaires, marge estimée, articles vendus, graphique par jour, dernières ventes, sélecteur 7 / 30 / 90 jours |
| Stock | Liste des articles avec photo, filtres (Tous, En stock, Brouillon, Réservé, Vendu), bouton « Ajouter un article » |
| Scanner | « Bientôt disponible » |
| Annonces | Formulaire (nom, marque, taille, couleur, état) → « Générer l'annonce » → titre + description + bouton « Copier » |
| Envois | Suivi des colis : À expédier, En cours, Livré, Incident |

L'icône de profil en haut à droite ouvre un écran « Bientôt disponible » (profil, abonnement, compta).

## Lancer l'appli

```bash
npm install
npx expo start      # puis scanner le QR code avec l'app Expo Go sur ton téléphone
npx expo start --web  # ou dans le navigateur
```

## Structure

```
src/app/            écrans (Expo Router)
  (tabs)/           Accueil, Stock, Scanner, Annonces, Envois
  profil.tsx        écran profil (vide pour l'instant)
src/components/     logo, barre du bas, graphique, photos d'exemple, éléments d'interface
src/data/           données de démo et état de l'appli
src/theme.ts        couleurs (violet) et styles communs
```

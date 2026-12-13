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
| Stock | Liste des articles avec photo, filtres (Tous, En stock, Brouillon, Réservé, Vendu), bouton « Ajouter un article » (prix d'achat et de vente obligatoires, marque et couleur dans une liste) |
| Scanner | « Bientôt disponible » |
| Annonces | « Prendre une photo / Importer » (coach photo + IA) ou formulaire à la main → titre, description, mots-clés, bouton « Copier » et estimation du prix |
| Envois | Suivi des colis : À expédier, En cours, Livré, Incident |

L'icône de profil en haut à droite ouvre un écran « Bientôt disponible » (profil, abonnement, compta).

## Annonce en photo

1. **Coach photo** (sans IA) : cadre de centrage, conseils, et liste des photos à prendre (face, dos, étiquette, détails).
2. **IA** : détecte le type, la marque, la couleur, la taille (si visible) et l'état, remplit les champs et écrit un titre, une description qui mentionne les défauts visibles, et des mots-clés.
3. **Estimation du prix** : prix conseillé, fourchette « vente rapide » / « prix max » et explication.
4. L'article est ajouté automatiquement au Stock (en brouillon, au prix conseillé).

En mode démo, l'IA n'est pas branchée : `src/data/ai.ts` renvoie des exemples réalistes (pull Ralph Lauren, jean Levi's, robe Zara). La vraie IA remplacera le contenu de `analyzePhotos`.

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
  photo.tsx         coach photo (prise de vue / import)
  profil.tsx        écran profil (vide pour l'instant)
src/components/     logo, barre du bas, graphique, photos d'exemple, éléments d'interface
src/data/           données de démo, IA simulée (ai.ts), listes marques/couleurs, état de l'appli
src/theme.ts        couleurs (violet) et styles communs
```

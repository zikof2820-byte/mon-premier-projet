# Installer ARENA AI sur ton iPhone

Tu as un PC et un iPhone : deux façons de faire, aucune ne demande de Mac.

## 1. Depuis ton PC, sur ton Wi-Fi

1. Installe [Node.js](https://nodejs.org) (version 20 ou plus) sur le PC.
2. Télécharge le projet : bouton vert **Code** sur GitHub, puis **Download ZIP**, sur la branche `claude/festive-cori-so2wi0`. Décompresse-le.
3. Ouvre un terminal dans le dossier et lance `node server/serve.mjs`. Si Windows demande une autorisation réseau, accepte pour les réseaux privés.
4. Le terminal affiche une adresse comme `http://192.168.1.20:8080`. Ouvre-la dans Safari sur l'iPhone, connecté au même Wi-Fi.
5. Bouton **Partager**, puis **Sur l'écran d'accueil**.

Limite : le PC doit rester allumé. Safari n'autorise le mode hors ligne que sur une adresse `https`.

### Importer tes Brawlers et tes résultats (facultatif)

1. Crée un compte sur [developer.brawlstars.com](https://developer.brawlstars.com), puis une clé avec l'adresse IP Internet de ta maison.
2. Colle la clé dans un fichier `server/cle-api.txt` et relance le serveur.
3. Dans l'onglet **Brawl Stars**, entre ton tag de joueur et appuie sur **Importer mon compte**.

La clé reste sur ton PC. L'app ne demande jamais ton mot de passe Supercell et ne fait que lire des données publiques.

## 2. En ligne, avec le mode hors ligne

Le fichier `.github/workflows/pages.yml` met l'application en ligne sur GitHub Pages, à une adresse **publique**.

1. Fusionne la branche dans `main`.
2. Sur GitHub : **Settings**, **Pages**, **Source : GitHub Actions**.
3. Relance le flux « Mise en ligne » dans l'onglet **Actions**, puis ouvre l'adresse affichée dans Safari et ajoute-la à l'écran d'accueil.

L'import du compte ne fonctionne pas dans cette version : il lui faut la clé restée sur ton PC.

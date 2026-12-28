# ARENA AI

Une IA qui joue seule dans un simulateur d'arène original, et une application iPhone (web) qui la montre, la mesure et donne des conseils pour Brawl Stars.

Projet non officiel, ni approuvé ni sponsorisé par Supercell. Il ne lit pas, ne modifie pas et ne contrôle pas Brawl Stars. Le simulateur utilise des combattants et des cartes originaux.

- État de chaque fonctionnalité : [STATUS.md](STATUS.md)
- Ce qu'il reste à faire : [FEUILLE-DE-ROUTE.md](FEUILLE-DE-ROUTE.md)
- Conception : [docs/superpowers/specs](docs/superpowers/specs)

## Utiliser

Il faut Rust, Node et la cible `wasm32-unknown-unknown` (`rustup target add wasm32-unknown-unknown`).

```sh
./build-app.sh                 # compile le moteur pour l'application
npx serve app                  # sert l'application en local
```

Sur iPhone, l'application doit être servie en HTTPS. Dans Safari : Partager, puis « Sur l'écran d'accueil ».

## Tester et mesurer

```sh
cargo test --release           # moteur, IA, pont WebAssembly
npm test                       # conseils Brawl Stars
node tests/app.e2e.mjs         # parcours complet de l'application (Playwright)
cargo build --release
./target/release/arena-eval bench 1000 reports/bench.json                       # validation, environ 4 min sur 4 cœurs
./target/release/arena-eval draft 2000 data/sim/draft.json reports/draft.json   # réapprend la sélection
```

## Entraîner l'IA de combat

```sh
./target/release/arena-eval train 14 candidat.json 16 24 1
./target/release/arena-eval promote 2000 candidat.json data/sim/params.json reports/promotion.json
```

Copier `candidat.json` dans `data/sim/params.json` seulement si le résultat est `PROMUE` et si `bench` ne montre aucun recul. Puis relancer `draft` et `build-app.sh`.

## Organisation

| Dossier | Rôle |
|---|---|
| `crates/arena-sim` | Simulateur déterministe, cinq modes. Ignore tout de l'IA. |
| `crates/arena-ai` | Perception retardée, prédiction, décision, tir, sélection, bots de référence |
| `crates/arena-eval` | Mesures, entraînement, promotion |
| `crates/arena-wasm` | Pont vers le navigateur |
| `data/sim` | Combattants, cartes, paramètres et modèle de sélection |
| `data/brawlstars` | Brawlers réels, avec sources et date |
| `savoir` | Fiches de jeu des vrais Brawlers et niveau de maîtrise |
| `app` | Application web |

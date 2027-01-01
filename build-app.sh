#!/bin/sh
# Compile le moteur pour le navigateur et rassemble l'application dans app/.
set -e
cd "$(dirname "$0")"
cargo build --release -p arena-wasm --target wasm32-unknown-unknown
cp target/wasm32-unknown-unknown/release/arena_wasm.wasm app/arena.wasm
mkdir -p app/data
cp reports/bench.json reports/progress.json reports/draft.json data/brawlstars/brawlers.json app/data/

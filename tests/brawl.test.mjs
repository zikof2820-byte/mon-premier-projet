import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { recommend, analyseMap, TERRAINS, personal, MODES, spacing, importAccount } from "../app/brawl.js";
const { brawlers } = JSON.parse(readFileSync(new URL("../data/brawlstars/brawlers.json", import.meta.url)));
const all = brawlers.map((b) => b.name);
const base = { brawlers, owned: all, terrain: TERRAINS.mixte };

test("111 Brawlers, chacun avec une classe sourcée", () => {
  assert.equal(brawlers.length, 111);
  for (const b of brawlers) assert.ok(b.class in MODES.gemmes.fit && b.class_source, b.name);
});
test("ne propose que des Brawlers possédés et libres", () => {
  const r = recommend({ ...base, owned: ["Colt", "Poco", "Bull"], mode: "ballon", allies: ["Bull"], enemies: ["Piper"] });
  assert.deepEqual(r.map((x) => x.name).sort(), ["Colt", "Poco"]);
});
test("Brawl Ball : tank et défenseur déjà pris, on prend un attaquant", () => {
  const r = recommend({ ...base, mode: "ballon", allies: ["Rosa", "Penny"] });
  assert.ok(["damage", "assassin"].includes(r[0].class), r[0].class);
});
test("Braquage : défense assurée, on prend des dégâts au coffre", () => {
  const r = recommend({ ...base, mode: "braquage", allies: ["Penny", "Jessie"] });
  assert.equal(r[0].class, "damage");
});
test("le terrain change le choix en Hors-jeu", () => {
  const top = (t) => recommend({ ...base, mode: "horsjeu", terrain: TERRAINS[t] })[0].class;
  assert.equal(top("ouverte"), "marksman");
  assert.notEqual(top("fermee"), "marksman");
});
test("analyse d'une carte saisie", () => {
  assert.equal(analyseMap(Array(12).fill("............").join("\n")).kind, "ouverte");
  assert.equal(analyseMap(Array(6).fill("#.#.#.#.#\n.........".replace(/\./g, ".")).join("\n")).kind !== "ouverte", true);
  assert.ok(analyseMap("#####\n#...#\n##.##\n#...#\n#####").chokes.length >= 1);
  assert.throws(() => analyseMap("...\n.."));
  assert.throws(() => analyseMap(Array(6).fill("..x..").join("\n")));
});
test("les résultats personnels pèsent peu au début", () => {
  const h = (n) => Array(n).fill({ brawler: "Colt", mode: "gemmes", win: true });
  assert.ok(personal(h(1), "Colt", "gemmes").adjust < 0.2);
  assert.ok(personal(h(30), "Colt", "gemmes").adjust > 1);
});
test("statistiques : une portée incohérente reste inconnue", () => {
  const known = brawlers.filter((b) => b.range);
  assert.equal(brawlers.filter((b) => b.hp > 2000 && b.hp < 8000 && b.stats_source).length, 111);
  assert.ok(known.length >= 95);
  for (const b of known) assert.ok(b.range > 1 && b.range <= 12, b.name);
});
test("distances à tenir selon les portées réelles", () => {
  const g = (n) => brawlers.find((b) => b.name === n);
  assert.match(spacing(g("Piper"), [g("Shelly")])[0], /entre 7,7 et 10 cases/);
  assert.match(spacing(g("Shelly"), [g("Piper")])[0], /approche/);
  assert.deepEqual(spacing(g("Piper"), [g("Finx")]), []);
});
test("import du compte : noms traduits, résultats sans doublon", () => {
  const acc = { brawlers: [{ name: "EL PRIMO" }, { name: "LARRY & LAWRIE" }, { name: "R-T" }, { name: "FUTUR" }], results: [{ brawler: "EL PRIMO", mode: "gemmes", win: true, date: 5 }] };
  const a = importAccount(acc, brawlers);
  assert.deepEqual(a.owned, ["El Primo", "Larry & Lawrie", "R-T"]);
  assert.deepEqual(a.unknown, ["FUTUR"]);
  assert.equal(importAccount(acc, brawlers, a.results).added.length, 0);
});

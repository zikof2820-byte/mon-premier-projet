import test from "node:test";
import assert from "node:assert/strict";
import { createServer, request } from "node:http";
import { makeServer, cleanTag } from "../server/serve.mjs";

const up = (s) => new Promise((r) => s.listen(0, "127.0.0.1", () => r(`http://127.0.0.1:${s.address().port}`)));
const PLAYER = { name: "Test", trophies: 100, brawlers: [{ name: "EL PRIMO", power: 9 }, { name: "MR. P", power: 3 }] };
const LOG = { items: [
  { battleTime: "20261227T101500.000Z", event: { mode: "gemGrab", map: "Hard Rock Mine" }, battle: { mode: "gemGrab", result: "victory", teams: [[{ tag: "#2PP0", brawler: { name: "EL PRIMO" } }], [{ tag: "#9", brawler: { name: "COLT" } }]] } },
  { battleTime: "20261227T100500.000Z", event: { mode: "soloShowdown" }, battle: { mode: "soloShowdown", rank: 7, players: [{ tag: "#2PP0", brawler: { name: "MR. P" } }] } },
  { battleTime: "20261227T095500.000Z", event: { mode: "duels" }, battle: { mode: "duels", result: "victory" } },
  { battleTime: "20261227T094500.000Z", event: { mode: "brawlBall" }, battle: { mode: "brawlBall", result: "draw", teams: [[{ tag: "#2PP0", brawler: { name: "EL PRIMO" } }]] } },
] };

test("tags", () => {
  assert.equal(cleanTag(" #2pp0 "), "2PP0");
  assert.equal(cleanTag("2PPO"), "2PP0");
  for (const bad of ["", "AB", "2PP0/../x", "%23", "HELLO"]) assert.equal(cleanTag(bad), null);
});
test("relais : compte, résultats, erreurs, clé jamais renvoyée", async () => {
  let calls = 0, seen;
  const api = createServer((q, r) => {
    calls++; seen = q.headers.authorization;
    const v = q.url === "/players/%232PP0" ? PLAYER : q.url === "/players/%232PP0/battlelog" ? LOG : null;
    r.writeHead(v ? 200 : q.url.includes("9999") ? 403 : 404).end(JSON.stringify(v ?? {}));
  });
  const s = makeServer({ token: "SECRET", api: await up(api) }), url = await up(s);
  const r = await fetch(url + "/api/player/%232pp0"), text = await r.text(), v = JSON.parse(text);
  assert.equal(r.status, 200);
  assert.equal(seen, "Bearer SECRET");
  assert.ok(!text.includes("SECRET"));
  assert.deepEqual(v.brawlers.map((b) => b.name), ["EL PRIMO", "MR. P"]);
  assert.deepEqual(v.results.map((x) => [x.brawler, x.mode, x.win]), [["EL PRIMO", "gemmes", true], ["MR. P", "survivant", false]]);
  assert.equal(v.results[0].date, Date.UTC(2026, 11, 27, 10, 15));
  await fetch(url + "/api/player/2PP0");
  assert.equal(calls, 2, "la deuxième demande vient du cache");
  assert.equal((await fetch(url + "/api/player/2222")).status, 404);
  assert.match((await (await fetch(url + "/api/player/9999")).json()).error, /adresse IP/);
  assert.equal((await fetch(url + "/api/player/nope")).status, 400);
  assert.equal((await fetch(url + "/api/status", { method: "POST" })).status, 405);
  s.close(); api.close();
});
test("fichiers : app servie, rien en dehors", async () => {
  const s = makeServer(), url = await up(s), port = new URL(url).port;
  assert.match((await fetch(url + "/")).headers.get("content-type"), /html/);
  assert.equal((await fetch(url + "/arena.wasm")).headers.get("content-type"), "application/wasm");
  assert.equal((await fetch(url + "/api/player/2PP0")).status, 501);
  // fetch nettoie les « .. » : on envoie le chemin brut.
  const raw = (path) => new Promise((r) => request({ port, host: "127.0.0.1", path }, (x) => { x.resume(); r(x.statusCode); }).end());
  for (const p of ["/../server/serve.mjs", "/..%2fserver%2fserve.mjs", "/%2e%2e/package.json", "/..%5cpackage.json", "/%"]) assert.ok((await raw(p)) >= 400, p);
  s.close();
});

// Parcours de l'application au format iPhone. Usage : node tests/app.e2e.mjs [dossier de captures]
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import { join, extname, normalize } from "node:path";
import assert from "node:assert/strict";
const { chromium, devices } = createRequire(import.meta.url)("playwright");
const root = fileURLToPath(new URL("../app/", import.meta.url)), shots = process.argv[2];
const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".wasm": "application/wasm", ".png": "image/png", ".webmanifest": "application/manifest+json" };
const server = createServer(async (q, r) => {
  const p = normalize(decodeURIComponent(q.url.split("?")[0]));
  try { const b = await readFile(join(root, p.endsWith("/") ? p + "index.html" : p)); r.writeHead(200, { "content-type": types[extname(p) || ".html"] || "" }); r.end(b); }
  catch { r.writeHead(404); r.end(); }
}).listen(0);
await new Promise((r) => server.on("listening", r));
const url = `http://localhost:${server.address().port}/`;
const browser = await chromium.launch();
const ctx = await browser.newContext({ ...devices["iPhone 14"], defaultBrowserType: undefined });
const page = await ctx.newPage(), errors = [];
page.on("pageerror", (e) => errors.push(e.message));
page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
const snap = (n) => shots && page.screenshot({ path: join(shots, n + ".png") });
const tab = (n) => page.click(`[data-tab=${n}]`);
const noOverflow = async (n) => assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "débordement : " + n);
try {
  await page.goto(url);
  await page.waitForSelector("text=État du système");
  await snap("accueil"); await noOverflow("accueil");

  await tab("arene"); await noOverflow("arene"); await snap("arene");
  for (const mode of ["gemmes", "ballon", "coffre", "elimination", "survie"]) {
    await page.selectOption("#mode", mode);
    await page.click("#w");
    await page.click("[data-a=speed]"); await page.click("[data-a=speed]");
    await page.waitForTimeout(3500);
    assert.match(await page.textContent("#hud .score"), /0:\d\d/);
    assert.notEqual(await page.textContent("#why"), "");
    await snap("partie-" + mode);
    await page.click("#arena [data-a=quit]");
  }
  await page.selectOption("#mode", "gemmes"); await page.selectOption("#me", "2");
  await page.click("#p");
  await page.waitForTimeout(400);
  const pad = async (i) => (await page.locator(".pad").nth(i).boundingBox());
  const mv = await pad(0), fire = await pad(1);
  await page.mouse.move(mv.x + 60, mv.y + 60); await page.mouse.down(); await page.mouse.move(mv.x + 60, mv.y + 8);
  await page.waitForTimeout(1200); await snap("jouer"); await page.mouse.up();
  await page.mouse.click(fire.x + 56, fire.y + 56);
  await page.waitForTimeout(200);
  await page.click("[data-a=pause]"); await page.click("#arena [data-a=quit]");

  await page.selectOption("#foe", "fonceur"); await page.click("[data-n='20']");
  await page.waitForFunction(() => document.querySelector("#serie").textContent.startsWith("20 sur 20"), null, { timeout: 60000 });
  console.log("série :", await page.textContent("#serie"));

  await tab("selection"); await noOverflow("selection");
  await page.selectOption("[data-a='0']", "0"); await page.selectOption("[data-a='1']", "4");
  for (const i of [0, 1, 2]) await page.selectOption(`[data-f='${i}']`, String(i + 1));
  assert.equal(await page.locator(".pick").count(), 6);
  await page.click("[data-own='2']");
  assert.equal(await page.locator(".pick").count(), 5);
  await snap("selection");

  await tab("brawl"); await page.click("#own");
  for (const n of ["Colt", "Shelly", "Rosa", "Piper", "Poco"]) await page.click(`[data-own="${n}"]`);
  await page.click("#own");
  assert.equal(await page.locator(".pick").count(), 5);
  await page.selectOption("[data-a='0']", "Rosa");
  assert.equal(await page.locator(".pick b", { hasText: "Rosa" }).count(), 0);
  await page.locator("[data-r='1']").first().click();
  assert.ok(await page.isVisible("#undo"));
  await page.selectOption("[data-k=terrain]", "grille");
  await page.fill("#grid", Array(10).fill("..b.....b..").join("\n")); await page.locator("#grid").blur();
  await page.waitForSelector("text=/Carte (ouverte|mixte)/");
  await noOverflow("brawl"); await snap("brawl");
  await tab("mesures"); await noOverflow("mesures"); await snap("mesures");

  // Hors ligne : recharger sans réseau après installation du service worker.
  await page.evaluate(() => navigator.serviceWorker.ready);
  await page.waitForFunction(async () => (await (await caches.open("arena-1")).keys()).length >= 14);
  await page.reload(); await page.waitForSelector("text=Mesures");
  await ctx.setOffline(true); server.closeAllConnections(); server.close();
  await page.reload();
  await page.waitForSelector("h1:has-text('Mesures')");
  const real = errors.filter((e) => !/ERR_INTERNET|Failed to load/.test(e));
  assert.deepEqual(real, []);
  console.log("parcours complet réussi, hors ligne compris");
} catch (e) { await snap("echec"); console.error(e, errors); process.exitCode = 1; }
await browser.close(); server.close();

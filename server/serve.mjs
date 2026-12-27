// Sert l'application à ton iPhone sur ton Wi-Fi, et relaie l'API officielle de Brawl Stars en lecture seule.
// Lancement : node server/serve.mjs [port]
// Import du compte (facultatif) : clé de https://developer.brawlstars.com dans server/cle-api.txt ou BRAWL_TOKEN.
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { readFileSync } from "node:fs";
import { networkInterfaces } from "node:os";
import { extname, join, normalize, sep } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const APP = fileURLToPath(new URL("../app", import.meta.url));
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8", ".wasm": "application/wasm", ".png": "image/png", ".webmanifest": "application/manifest+json" };
const MODES = { gemGrab: "gemmes", brawlBall: "ballon", heist: "braquage", knockout: "horsjeu", soloShowdown: "survivant" };

/** « #2pp0 » → « 2PP0 », ou null si ce n'est pas un tag possible. */
export function cleanTag(raw) {
  const t = String(raw).trim().toUpperCase().replace(/^#/, "").replace(/O/g, "0");
  return /^[0289PYLQGRJCUV]{3,14}$/.test(t) ? t : null;
}
const when = (t) => Date.parse(String(t).replace(/^(\d{4})(\d\d)(\d\d)T(\d\d)(\d\d)(\d\d)/, "$1-$2-$3T$4:$5:$6"));

/** Garde seulement ce dont l'app a besoin : noms des Brawlers et résultats récents du joueur. */
export function digest(tag, player, log) {
  const results = [];
  for (const it of log?.items ?? []) {
    const b = it.battle ?? {}, mode = MODES[b.mode] ?? MODES[it.event?.mode];
    const me = [...(b.teams ?? []).flat(), ...(b.players ?? [])].find((p) => p.tag === "#" + tag);
    const brawler = me?.brawler?.name, date = when(it.battleTime);
    if (!mode || !brawler || !date) continue;
    const win = mode === "survivant" ? (b.rank ? b.rank <= 4 : null) : b.result === "victory" ? true : b.result === "defeat" ? false : null;
    if (win !== null) results.push({ brawler, mode, win, date, map: it.event?.map ?? "" });
  }
  return { name: player.name, trophies: player.trophies, brawlers: (player.brawlers ?? []).map((b) => ({ name: b.name, power: b.power })), results };
}

const WHY = {
  400: "Requête refusée par l'API.", 403: "Clé refusée. Elle est liée à une adresse IP : recrée-la avec l'adresse Internet actuelle de ta maison.",
  404: "Aucun joueur avec ce tag.", 429: "Trop de demandes, réessaie dans une minute.", 503: "L'API de Brawl Stars est en maintenance.",
};
export function makeServer({ token = "", api = "https://api.brawlstars.com/v1", app = APP } = {}) {
  const cache = new Map();
  async function ask(path) {
    let r;
    try { r = await fetch(api + path, { headers: { Authorization: `Bearer ${token}` }, signal: AbortSignal.timeout(10000) }); }
    catch { throw Object.assign(new Error("L'API de Brawl Stars ne répond pas."), { status: 502 }); }
    if (!r.ok) throw Object.assign(new Error(WHY[r.status] ?? "Erreur de l'API de Brawl Stars."), { status: r.status === 404 ? 404 : 502 });
    return r.json();
  }
  const send = (res, status, type, body) => res.writeHead(status, { "Content-Type": type, "Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff" }).end(body);
  const json = (res, status, v) => send(res, status, TYPES[".json"], JSON.stringify(v));
  return createServer(async (req, res) => {
    try {
      if (req.method !== "GET" && req.method !== "HEAD") return json(res, 405, { error: "Lecture seule." });
      const path = decodeURIComponent(new URL(req.url, "http://x").pathname);
      if (path === "/api/status") return json(res, 200, { relay: true, key: !!token });
      if (path.startsWith("/api/player/")) {
        const tag = cleanTag(path.slice(12));
        if (!tag) return json(res, 400, { error: "Ce tag n'est pas valide. Il est sous ton nom, dans ton profil du jeu." });
        if (!token) return json(res, 501, { error: "Aucune clé d'API sur le PC : voir INSTALLER.md." });
        const old = cache.get(tag);
        if (old && Date.now() - old.at < 60000) return json(res, 200, old.v);
        const [player, log] = await Promise.all([ask(`/players/%23${tag}`), ask(`/players/%23${tag}/battlelog`).catch(() => null)]);
        const v = digest(tag, player, log);
        if (cache.size > 50) cache.clear();
        cache.set(tag, { at: Date.now(), v });
        return json(res, 200, v);
      }
      const file = normalize(join(app, path.endsWith("/") ? path + "index.html" : path));
      if (!file.startsWith(app + sep)) return send(res, 403, "text/plain", "interdit");
      const type = TYPES[extname(file)];
      if (!type) return send(res, 404, "text/plain", "introuvable");
      return send(res, 200, type, await readFile(file));
    } catch (e) {
      if (e.code === "ENOENT" || e.code === "EISDIR") return send(res, 404, "text/plain", "introuvable");
      if (e instanceof URIError) return send(res, 400, "text/plain", "adresse invalide");
      return json(res, e.status ?? 500, { error: e.status ? e.message : "Erreur du serveur." });
    }
  });
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  let token = process.env.BRAWL_TOKEN ?? "";
  if (!token) try { token = readFileSync(new URL("cle-api.txt", import.meta.url), "utf8").trim(); } catch {}
  const port = Number(process.argv[2]) || 8080;
  makeServer({ token }).on("error", (e) => { console.error(e.code === "EADDRINUSE" ? `Le port ${port} est pris. Essaie : node server/serve.mjs ${port + 1}` : e.message); process.exit(1); })
    .listen(port, () => {
      const ips = Object.values(networkInterfaces()).flat().filter((i) => i.family === "IPv4" && !i.internal).map((i) => i.address);
      console.log("ARENA AI est prête.\nSur ton iPhone, connecté au même Wi-Fi, ouvre dans Safari :");
      for (const ip of ips) console.log(`  http://${ip}:${port}`);
      console.log(`Import du compte Brawl Stars : ${token ? "clé trouvée" : "pas de clé (facultatif, voir INSTALLER.md)"}\nCtrl+C pour arrêter.`);
    });
}

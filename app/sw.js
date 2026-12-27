// Réseau d'abord pour recevoir les mises à jour, copie locale en cas de coupure.
const CACHE = "arena-3";
const FILES = ["./", "index.html", "style.css", "main.js", "arena.js", "engine.js", "worker.js", "brawl.js", "arena.wasm", "data/bench.json", "data/draft.json", "data/brawlers.json", "data/progress.json", "manifest.webmanifest", "icon-180.png"];
self.addEventListener("install", (e) => e.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILES)).then(() => self.skipWaiting())));
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((k) => Promise.all(k.filter((n) => n.startsWith("arena-") && n !== CACHE).map((n) => caches.delete(n)))).then(() => self.clients.claim())));
self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET" || new URL(e.request.url).origin !== location.origin) return;
  e.respondWith(fetch(e.request).then((r) => {
    if (r.ok) { const copy = r.clone(); caches.open(CACHE).then((c) => c.put(e.request, copy)); }
    return r;
  }).catch(() => caches.match(e.request, { ignoreSearch: true }).then((r) => r || Response.error())));
});

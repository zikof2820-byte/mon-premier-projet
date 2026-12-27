import { loadEngine } from "./engine.js";
import { playArena } from "./arena.js";
import { CLASSES, MODES, TERRAINS, analyseMap, recommend, spacing, importAccount } from "./brawl.js";

const $ = (s, r = document) => r.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const pct = (v, d = 0) => (v * 100).toFixed(d).replace(".", ",") + " %";
const num = (v, d = 2) => Number(v).toFixed(d).replace(".", ",");
// Si le stockage est refusé, on garde au moins les réglages le temps de la visite.
const mem = {};
const store = {
  get(k, d) { try { return JSON.parse(mem["arena." + k] ?? localStorage.getItem("arena." + k)) ?? d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem("arena." + k, JSON.stringify(v)); } catch { mem["arena." + k] = JSON.stringify(v); } },
};
const view = $("#view");
const SIM = { survie: "Survie solo", gemmes: "Gemmes", ballon: "Ballon", coffre: "Coffre", elimination: "Élimination" };
const FOES = { arena: "IA ARENA V2", "arena-v1": "IA ARENA V1", tacticien: "Bot tacticien", distance: "Bot à distance", fonceur: "Bot fonceur", aleatoire: "Bot aléatoire" };
let call, info, bench, draftRep, bs, progress;

const icon = (p) => `<svg viewBox="0 0 24 24" aria-hidden="true">${p}</svg>`;
const TABS = {
  accueil: ["Accueil", icon('<path d="M4 11l8-7 8 7v9h-5v-6H9v6H4z"/>'), home],
  arene: ["Arène", icon('<circle cx="12" cy="12" r="8"/><path d="M12 2v5M12 17v5M2 12h5M17 12h5"/>'), arena],
  selection: ["Sélection", icon('<path d="M5 4h6v7H5zM13 4h6v7h-6zM5 13h6v7H5z"/><path d="M14 17l2 2 4-4"/>'), draft],
  brawl: ["Brawl Stars", icon('<path d="M12 3l2.7 5.8 6.3.7-4.7 4.3 1.3 6.2L12 16.900l-5.600 3.100 1.300-6.200L3 9.500l6.300-.7z"/>'), brawl],
  mesures: ["Mesures", icon('<path d="M4 20V10M10 20V4M16 20v-7M21 20H3"/>'), measures],
};
function go(id) {
  if (!TABS[id]) id = "accueil";
  history.replaceState(null, "", "#" + id);
  $("#tabs").innerHTML = Object.entries(TABS).map(([k, [n, i]]) => `<button data-tab="${k}" ${k === id ? 'aria-current="page"' : ""}>${i}${n}</button>`).join("");
  TABS[id][2]();
  scrollTo(0, 0);
}
$("#tabs").addEventListener("click", (e) => { const b = e.target.closest("[data-tab]"); if (b) go(b.dataset.tab); });

const opts = (o, sel) => Object.entries(o).map(([k, v]) => `<option value="${esc(k)}" ${k === String(sel) ? "selected" : ""}>${esc(v)}</option>`).join("");
const maps = (mode) => Object.fromEntries(info.maps.filter((m) => m.solo === (mode === "survie")).map((m) => [m.id, m.name]));
const fighters = (extra = {}) => ({ ...extra, ...Object.fromEntries(info.fighters.map((f, i) => [i, `${f.name} (${ROLES[f.role]})`])) });
const ROLES = { tank: "tank", assassin: "assassin", sniper: "tireur d'élite", thrower: "lanceur", support: "soutien", versatile: "polyvalent" };

function home() {
  const h = store.get("history", []), ok = bench.rows.filter((r) => r.ok).length;
  const mine = h.filter((x) => x.human);
  view.innerHTML = `<h1>ARENA AI</h1><p class="dim">Une IA qui joue seule dans son simulateur, et un conseiller pour Brawl Stars.</p>
    <div class="row" style="margin:18px 0"><button class="btn main" data-w="1">Regarder l'IA jouer</button><button class="btn" data-w="0">Jouer contre elle</button></div>
    <h2>État du système</h2>
    <table><tr><td>Moteur et IA</td><td class="n ok">prêts</td></tr>
    <tr><td>Critères de validation atteints</td><td class="n">${ok} sur ${bench.rows.length}</td></tr>
    <tr><td>Utilisable hors ligne</td><td class="n" id="off">vérification…</td></tr>
    <tr><td>Connexion</td><td class="n">${navigator.onLine ? "en ligne" : "hors ligne"}</td></tr>
    <tr><td>Données Brawl Stars vérifiées le</td><td class="n">${new Date(bs.checked).toLocaleDateString("fr")}</td></tr></table>
    <h2>Tes parties dans l'arène</h2>${h.length ? `<p>${h.length} partie${h.length > 1 ? "s" : ""}, dont ${mine.length} jouée${mine.length > 1 ? "s" : ""} par toi (${mine.filter((x) => x.win).length} réussies).</p>
    <table>${h.slice(-6).reverse().map((x) => `<tr><td>${esc(SIM[x.mode])}<br><small class="dim">${new Date(x.date).toLocaleString("fr", { dateStyle: "short", timeStyle: "short" })} · ${x.human ? "toi" : "IA"} avec ${esc(info.fighters[x.fighter]?.name ?? "?")}</small></td><td class="n">${esc(x.title)}</td></tr>`).join("")}</table>` : `<p class="dim">Aucune partie pour l'instant. Lance-en une depuis l'Arène.</p>`}
    <h2>Réglages</h2>
    <label class="f">Temps de réaction de l'IA : <b id="dl">${store.get("delay", 200)} ms</b><input type="range" id="delay" min="0" max="400" step="33.334" value="${store.get("delay", 200)}"></label>
    <p class="small dim">200 ms correspond à un bon joueur. À 0, l'IA réagit instantanément : c'est plus fort, mais pas plus intelligent.</p>
    <div class="row"><button class="btn" id="exp">Copier mes données</button><button class="btn" id="del">Effacer mes données</button></div>
    <p class="small dim" style="margin-top:18px">${esc(bs.note)} Le simulateur utilise des combattants et des cartes originaux. L'app ne lit pas et ne contrôle pas Brawl Stars.</p>`;
  view.querySelectorAll("[data-w]").forEach((b) => (b.onclick = () => { store.set("setup", { ...store.get("setup", {}), watch: b.dataset.w === "1" }); start(); }));
  $("#delay").oninput = (e) => { const v = Math.round(e.target.value); store.set("delay", v); $("#dl").textContent = v + " ms"; };
  $("#exp").onclick = async (e) => {
    const text = JSON.stringify({ history: h, owned: store.get("owned", []), results: store.get("results", []) });
    try { await navigator.clipboard.writeText(text); e.target.textContent = "Copié : colle-les dans une note"; } catch { e.target.textContent = "Copie refusée par le navigateur"; }
  };
  $("#del").onclick = (e) => {
    if (e.target.dataset.sure) { Object.keys(localStorage).filter((k) => k.startsWith("arena.")).forEach((k) => localStorage.removeItem(k)); return go("accueil"); }
    e.target.dataset.sure = 1; e.target.textContent = "Tout effacer ? Appuie encore";
  };
  const ready = "caches" in window ? caches.keys().then((k) => k.some((n) => n.startsWith("arena-"))) : Promise.resolve(false);
  ready.catch(() => false).then((r) => { const o = $("#off"); if (o) { o.textContent = r ? "oui" : "pas encore"; o.className = "n " + (r ? "ok" : ""); } });
}

function setup() {
  const s = { mode: "gemmes", map: "", foe: "arena", me: "", watch: true, ...store.get("setup", {}) };
  if (!maps(s.mode)[s.map]) s.map = Object.keys(maps(s.mode))[0];
  return s;
}
function start() {
  const s = setup(), solo = s.mode === "survie", n = solo ? 10 : 6, r = () => Math.floor(Math.random() * info.fighters.length);
  const picks = Array.from({ length: n }, r);
  if (s.me !== "" && info.fighters[s.me]) picks[0] = Number(s.me);
  const players = Array.from({ length: n }, (_, i) => (i === 0 && !s.watch ? "humain" : i < (solo ? 1 : 3) ? "arena" : s.foe));
  playArena({ call, info, req: { op: "new", mode: s.mode, map: s.map, picks, players, delay_ms: store.get("delay", 200), seed: (Math.random() * 1e9) | 0 },
    onEnd: (g) => store.set("history", [...store.get("history", []), g].slice(-200)), onClose: () => go(location.hash.slice(1)) });
}
let worker;
function arena() {
  const s = setup();
  view.innerHTML = `<h1>Arène</h1><p class="dim">L'IA voit seulement ce qu'un joueur verrait, avec son temps de réaction.</p>
    <div class="two"><label class="f">Mode<select id="mode">${opts(SIM, s.mode)}</select></label><label class="f">Carte<select id="map">${opts(maps(s.mode), s.map)}</select></label>
    <label class="f">Combattant<select id="me">${opts(fighters({ "": "Au hasard" }), s.me)}</select></label><label class="f">Adversaires<select id="foe">${opts(FOES, s.foe)}</select></label></div>
    <div class="row"><button class="btn main" id="w">Regarder l'IA</button><button class="btn" id="p">Jouer moi-même</button></div>
    <p class="small dim" style="margin-top:10px">Manette gauche pour marcher, droite pour viser. Un appui bref vise tout seul.</p>
    <h2>Série de simulations</h2><p class="dim">L'IA ARENA contre les adversaires choisis, sur cet appareil. En équipe, mêmes combattants des deux côtés.</p>
    <div class="row"><button class="btn" data-n="20">20 parties</button><button class="btn" data-n="100">100 parties</button><button class="btn" id="stop" hidden>Arrêter</button></div><p id="serie" aria-live="polite" style="margin-top:12px"></p>
    <h2>Combattants</h2><div class="scroll"><table><tr><th>Nom</th><th class="n">Vie</th><th class="n">Vitesse</th><th class="n">Portée</th><th class="n">Dégâts</th></tr>
    ${info.fighters.map((f) => `<tr><td>${esc(f.name)}<br><small class="dim">${ROLES[f.role]}</small></td><td class="n">${f.hp}</td><td class="n">${num(f.speed)}</td><td class="n">${num(f.attack.range, 1)}</td><td class="n">${f.attack.damage}${f.attack.count > 1 ? " × " + f.attack.count : ""}</td></tr>`).join("")}</table></div>`;
  const save = () => store.set("setup", { ...s, mode: $("#mode").value, map: $("#map").value, me: $("#me").value, foe: $("#foe").value });
  $("#mode").onchange = () => { save(); arena(); };
  for (const id of ["map", "me", "foe"]) $("#" + id).onchange = save;
  const run = (watch) => { save(); store.set("setup", { ...store.get("setup"), watch }); start(); };
  $("#w").onclick = () => run(true);
  $("#p").onclick = () => run(false);
  const stop = () => { worker?.terminate(); worker = null; const b = $("#stop"); if (b) b.hidden = true; view.querySelectorAll("[data-n]").forEach((b) => (b.disabled = false)); };
  $("#stop").onclick = stop;
  view.querySelectorAll("[data-n]").forEach((b) => (b.onclick = () => {
    save(); stop();
    const games = Number(b.dataset.n), c = setup();
    worker = new Worker(new URL("worker.js", import.meta.url), { type: "module" });
    view.querySelectorAll("[data-n]").forEach((x) => (x.disabled = true));
    $("#stop").hidden = false; $("#serie").textContent = "Simulation en cours…";
    worker.onmessage = ({ data: d }) => {
      const out = $("#serie");
      if (!out) return stop();
      if (d.error) { out.textContent = "La série s'est arrêtée : " + d.error; return stop(); }
      const [lo, hi] = wilson(d.wins, d.done);
      out.innerHTML = `<b>${d.done} sur ${games}</b> · ${c.mode === "survie" ? `classement moyen ${num(d.rank)} · ${d.wins} fois premier` : `${pct(d.wins / d.done)} de victoires (entre ${pct(lo)} et ${pct(hi)} à 95 %) · ${d.draws} nuls`}`;
      if (d.done === games) stop();
    };
    worker.onerror = () => { const o = $("#serie"); if (o) o.textContent = "La série n'a pas pu démarrer sur cet appareil."; stop(); };
    worker.postMessage({ games, mode: c.mode, map: c.map, foe: c.foe, delay: store.get("delay", 200), nf: info.fighters.length });
  }));
}
function wilson(k, n) {
  const z = 1.96, p = k / n, d = 1 + (z * z) / n, c = p + (z * z) / (2 * n), h = z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n));
  return [(c - h) / d, (c + h) / d];
}

const chips = (list, on, attr) => list.map(([k, n]) => `<button class="chip" data-${attr}="${esc(k)}" aria-pressed="${on.includes(k)}">${esc(n)}</button>`).join("");
const toggle = (a, v) => (a.includes(v) ? a.filter((x) => x !== v) : [...a, v]);

function draft() {
  const all = info.fighters.map((_, i) => i);
  const s = { mode: "gemmes", map: "plaine", owned: all, allies: ["", ""], foes: ["", "", ""], ...store.get("draft", {}) };
  const nums = (a) => a.filter((x) => x !== "").map(Number);
  const r = call({ op: "draft", mode: s.mode, map: s.map, owned: s.owned, allies: nums(s.allies), foes: nums(s.foes) });
  const { survie, ...team } = SIM, word = (v) => (v > 0.12 ? "favorable" : v < -0.12 ? "défavorable" : "neutre");
  view.innerHTML = `<h1>Sélection</h1><p class="dim">Pour le simulateur. Le modèle a appris sur ${draftRep.train_games_per_mode * 4} parties entre IA.</p>
    <div class="two"><label class="f">Mode<select data-k="mode">${opts(team, s.mode)}</select></label><label class="f">Carte<select data-k="map">${opts(maps(s.mode), s.map)}</select></label></div>
    <p class="small dim">Combattants disponibles</p><div class="chips">${chips(all.map((i) => [i, info.fighters[i].name]), s.owned, "own")}</div>
    <h2>Alliés</h2><div class="two">${s.allies.map((v, i) => `<select aria-label="Allié ${i + 1}" data-a="${i}">${opts(fighters({ "": "Pas encore choisi" }), v)}</select>`).join("")}</div>
    <h2>Adversaires</h2><div class="two">${s.foes.map((v, i) => `<select aria-label="Adversaire ${i + 1}" data-f="${i}">${opts(fighters({ "": "Pas encore choisi" }), v)}</select>`).join("")}</div>
    <h2>Meilleurs choix</h2>${r.length ? r.map((p, i) => `<div class="pick"><span class="rank">${i + 1}</span><div><b>${esc(info.fighters[p.fighter].name)}</b> <span class="dim">${ROLES[info.fighters[p.fighter].role]}</span><br><span class="small">Carte ${word(p.map)} · alliés ${word(p.synergy)} · adversaires ${word(p.counter)}</span></div>
    ${nums(s.allies).length === 2 && nums(s.foes).length === 3 ? `<span style="margin-left:auto" class="n">${pct(p.win)}</span>` : ""}</div>`).join("") : '<p class="dim">Choisis au moins un combattant disponible.</p>'}
    <p class="small dim">La chance de victoire s'affiche quand les deux équipes sont complètes.</p>`;
  const save = () => { store.set("draft", s); draft(); };
  view.querySelectorAll("[data-k]").forEach((e) => (e.onchange = () => { s[e.dataset.k] = e.value; save(); }));
  view.querySelectorAll("[data-own]").forEach((e) => (e.onclick = () => { s.owned = toggle(s.owned, Number(e.dataset.own)); save(); }));
  view.querySelectorAll("[data-a]").forEach((e) => (e.onchange = () => { s.allies[e.dataset.a] = e.value; save(); }));
  view.querySelectorAll("[data-f]").forEach((e) => (e.onchange = () => { s.foes[e.dataset.f] = e.value; save(); }));
}

let query = "", showOwned = false;
function brawl() {
  const s = { mode: "gemmes", terrain: "mixte", grid: "", allies: ["", ""], enemies: ["", "", ""], ...store.get("brawl", {}) };
  const owned = store.get("owned", []), results = store.get("results", []), m = MODES[s.mode], team = m.team > 1;
  let terrain = TERRAINS[s.terrain], read = "", bad = "";
  if (s.terrain === "grille") {
    terrain = TERRAINS.mixte;
    try { const a = analyseMap(s.grid); terrain = a; read = `Carte ${a.kind}, ${pct(a.bush)} de buissons, ${a.chokes.length} case${a.chokes.length > 1 ? "s" : ""} de passage étroit.`; } catch (e) { bad = e.message + " En attendant, terrain mixte."; }
  }
  const saved = store.get("maps", {});
  const f = (a) => (team ? a.filter(Boolean) : []);
  const top = recommend({ brawlers: bs.brawlers, owned, mode: s.mode, terrain, allies: f(s.allies), enemies: f(s.enemies), history: results }).slice(0, 5);
  const names = opts({ "": "Pas encore choisi", ...Object.fromEntries(bs.brawlers.map((b) => [b.name, b.name])) });
  const pick = (v) => names.replace(`value="${esc(v)}" `, `value="${esc(v)}" selected `).replace('value="" selected', v ? 'value=""' : 'value="" selected');
  view.innerHTML = `<h1>Brawl Stars</h1><p class="dim">Tu indiques la carte et les choix, l'app conseille parmi tes Brawlers. Elle ne voit pas ta partie.</p>
    <h2>Mes Brawlers : ${owned.length} sur ${bs.total}</h2><button class="btn" id="own">${showOwned ? "Fermer la liste" : "Modifier la liste"}</button>
    <div ${showOwned ? "" : "hidden"}><label class="f" style="margin-top:12px">Chercher<input type="search" id="q" value="${esc(query)}"></label><div class="row" style="margin-bottom:8px"><button class="btn" id="all">Tout cocher</button><button class="btn" id="none">Tout décocher</button></div><div class="chips owned"></div></div>
    <div id="link"></div>
    <h2>Situation</h2>${Object.keys(saved).length ? `<label class="f">Mes cartes<select id="load">${opts({ "": "Choisir une carte enregistrée", ...Object.fromEntries(Object.keys(saved).map((k) => [k, k])) }, "")}</select></label>` : ""}<div class="two"><label class="f">Mode<select data-k="mode">${opts(Object.fromEntries(Object.entries(MODES).map(([k, v]) => [k, v.name])), s.mode)}</select></label>
    <label class="f">Terrain<select data-k="terrain">${opts({ ouverte: "Ouvert", mixte: "Mixte", fermee: "Beaucoup de murs", buissons: "Beaucoup de buissons", grille: "Dessiner la carte" }, s.terrain)}</select></label></div>
    ${s.terrain === "grille" ? `<label class="f">Carte : # mur, b buisson, w eau, . sol<textarea id="grid" spellcheck="false" autocapitalize="off">${esc(s.grid)}</textarea></label><p class="small ${bad ? "ko" : ""}">${esc(bad || read)}</p>` : ""}
    <div class="row" style="margin-bottom:12px"><input id="mapname" aria-label="Nom de la carte" placeholder="Nom de la carte" maxlength="40" value="${esc(s.name || "")}"><button class="btn" id="keep">Enregistrer la carte</button></div>
    ${team ? `<label class="f">Alliés</label><div class="two">${s.allies.map((v, i) => `<select aria-label="Allié ${i + 1}" data-a="${i}">${pick(v)}</select>`).join("")}</div>
    <label class="f" style="margin-top:12px">Adversaires</label><div class="two">${s.enemies.map((v, i) => `<select aria-label="Adversaire ${i + 1}" data-e="${i}">${pick(v)}</select>`).join("")}</div>` : ""}
    <h2>Conseils</h2>${owned.length ? top.map((p, i) => `<div class="pick"><span class="rank">${i + 1}</span><div style="flex:1"><b>${esc(p.name)}</b> <span class="dim">${CLASSES[p.class]}</span><br><span class="small">${esc(p.why.join(" · ") || "choix neutre ici")}</span>${stat(p.name)}${i === 0 ? spacing(bs.brawlers.find((b) => b.name === p.name), f(s.enemies).map((n) => bs.brawlers.find((b) => b.name === n))).map((x) => `<br><span class="small">${esc(x)}</span>`).join("") : ""}
      <div class="row" style="margin-top:8px"><button class="chip" data-r="1" data-b="${esc(p.name)}">Gagné avec</button><button class="chip" data-r="0" data-b="${esc(p.name)}">Perdu avec</button></div></div></div>`).join("") : '<p class="dim">Commence par cocher les Brawlers que tu possèdes.</p>'}
    <p class="small dim" style="margin-top:12px">Conseils fondés sur les classes, les portées et des règles écrites à la main, pas sur des statistiques de victoire. ${results.length ? `Tes ${results.length} résultats enregistrés les ajustent peu à peu.` : "Note tes résultats pour les ajuster."}</p>
    ${results.length ? `<button class="btn" id="undo">Annuler le dernier résultat</button>` : ""}
    <h2>Plan de jeu : ${esc(m.name)}</h2><ul style="padding-left:20px;margin:0">${m.plan.map((x) => `<li style="margin-bottom:8px">${esc(x)}</li>`).join("")}</ul>`;
  const save = () => { const y = scrollY; store.set("brawl", s); brawl(); scrollTo(0, y); };
  const list = () => { $(".owned").innerHTML = chips(bs.brawlers.filter((b) => b.name.toLowerCase().includes(query.toLowerCase())).map((b) => [b.name, b.name]), store.get("owned", []), "own"); };
  list();
  $("#own").onclick = () => { showOwned = !showOwned; save(); };
  $("#q").oninput = (e) => { query = e.target.value; list(); };
  $("#all").onclick = () => { store.set("owned", bs.brawlers.map((b) => b.name)); save(); };
  $("#none").onclick = () => { store.set("owned", []); save(); };
  $(".owned").onclick = (e) => { const b = e.target.closest("[data-own]"); if (b) { store.set("owned", toggle(store.get("owned", []), b.dataset.own)); const t = $(".owned").scrollTop; save(); $(".owned").scrollTop = t; } };
  view.querySelectorAll("[data-k]").forEach((e) => (e.onchange = () => { s[e.dataset.k] = e.value; save(); }));
  view.querySelectorAll("[data-a]").forEach((e) => (e.onchange = () => { s.allies[e.dataset.a] = e.value; save(); }));
  view.querySelectorAll("[data-e]").forEach((e) => (e.onchange = () => { s.enemies[e.dataset.e] = e.value; save(); }));
  linkAccount(s);
  $("#keep").onclick = () => { const n = $("#mapname").value.trim(); if (!n) return $("#mapname").focus(); s.name = n; store.set("maps", { ...saved, [n]: { mode: s.mode, terrain: s.terrain, grid: s.grid } }); save(); };
  if ($("#load")) $("#load").onchange = (e) => { const m = saved[e.target.value]; if (m) { Object.assign(s, m, { name: e.target.value }); save(); } };
  if ($("#grid")) $("#grid").onchange = (e) => { s.grid = e.target.value; save(); };
  view.querySelectorAll("[data-r]").forEach((e) => (e.onclick = () => { store.set("results", [...results, { brawler: e.dataset.b, mode: s.mode, win: e.dataset.r === "1", date: Date.now() }]); save(); }));
  if ($("#undo")) $("#undo").onclick = () => { store.set("results", results.slice(0, -1)); save(); };
}
function stat(name) {
  const x = bs.brawlers.find((b) => b.name === name);
  if (!x?.hp) return "";
  return `<br><span class="small dim">Portée ${x.range ? num(x.range, 1) + " cases" : "inconnue"} · vie ${x.hp} au niveau 1 · vitesse ${x.speed}</span>`;
}
let relay;
async function linkAccount(s) {
  const box = $("#link");
  if (!box) return;
  relay ??= await fetch("api/status").then((r) => (r.ok ? r.json() : null)).catch(() => null) ?? {};
  if (!$("#link")) return;
  if (!relay.key) { box.innerHTML = `<p class="small dim">Import automatique : ${relay.relay ? "ajoute ta clé d'API sur le PC (voir INSTALLER.md)." : "disponible quand l'app est ouverte depuis ton PC (voir INSTALLER.md)."}</p>`; return; }
  box.innerHTML = `<label class="f">Ton tag de joueur<input id="tag" autocapitalize="characters" autocorrect="off" spellcheck="false" placeholder="#..." value="${esc(store.get("tag", ""))}"></label><button class="btn" id="imp">Importer mon compte</button><p class="small" id="impmsg" aria-live="polite">${esc(linkMsg)}</p>`;
  $("#imp").onclick = async (e) => {
    e.target.disabled = true; $("#impmsg").textContent = "Lecture du compte…";
    try {
      const r = await fetch("api/player/" + encodeURIComponent($("#tag").value.trim())), v = await r.json();
      if (!r.ok) throw new Error(v.error);
      const out = importAccount(v, bs.brawlers, store.get("results", []));
      store.set("tag", $("#tag").value.trim()); store.set("owned", out.owned); store.set("results", out.results);
      linkMsg = `${v.name} : ${out.owned.length} Brawlers et ${out.added.length} résultat${out.added.length > 1 ? "s" : ""} importés.${out.unknown.length ? " Non reconnus : " + out.unknown.join(", ") + "." : ""}`;
      brawl();
    } catch (err) { $("#impmsg").textContent = err.message || "Import impossible."; e.target.disabled = false; }
  };
}
let linkMsg = "";

function measures() {
  const value = (r) => (r.name.includes("µs") ? `${Math.round(r.value)} µs` : r.name.includes("classement") ? num(r.value) : pct(r.value, 1));
  const target = (r) => (r.at_least ? "au moins " : "au plus ") + (r.name.includes("µs") ? r.target + " µs" : r.name.includes("classement") ? r.target : pct(r.target));
  const bar = (v) => `<span class="bar"><i style="width:${Math.round(v * 100)}%"></i></span>`;
  view.innerHTML = `<h1>Mesures</h1>
    ${progress.duel ? `<h2>V2 contre V1</h2><p class="dim">La V2 est l'IA entraînée, celle de cette app. ${progress.duel.v2.games} parties, mêmes combattants des deux côtés. V1 contre elle-même : ${pct(progress.duel.control.points, 1)}, donc le test est équitable.</p>
    <table><tr><th>Mode</th><th class="n">Points de la V2</th><th class="n">Précision V2 / V1</th></tr>${progress.duel.v2.modes.map((m) => `<tr><td>${esc(SIM[m.mode])}${bar(m.points)}</td><td class="n"><b>${pct(m.points, 1)}</b><br><small class="dim">${m.wins} V · ${m.draws} N · ${m.losses} D</small></td><td class="n">${pct(m.nous.precision)} / ${pct(m.eux.precision)}</td></tr>`).join("")}</table>
    <p class="small dim">En survie contre neuf V1, rang moyen sur 10 : ${num(progress.duel.survival.v2.rank)} pour la V2, ${num(progress.duel.survival.v1.rank)} pour la V1. Gagner contre une autre IA ne prouve pas un niveau professionnel face à des humains.</p>` : ""}
    ${progress.after.length ? `<h2>Avant et après l'entraînement</h2><p class="dim">Points obtenus en équipe contre des adversaires de plus en plus forts : une victoire vaut 1, une égalité 0,5. ${progress.after[0].games} parties par niveau, les mêmes pour les deux versions.</p>
    <table><tr><th>Adversaire</th><th class="n">Avant</th><th class="n">Après</th></tr>${progress.after.map((r, i) => `<tr><td>${esc(r.name)}${bar(r.points)}</td><td class="n dim">${pct(progress.before[i].points, 1)}</td><td class="n"><b>${pct(r.points, 1)}</b><br><small class="dim">${pct(r.ic95[0])} à ${pct(r.ic95[1])}</small></td></tr>`).join("")}</table>
    <h2>Ce que chaque compétence apporte</h2><p class="dim">Points perdus contre l'ancienne version quand on coupe une compétence, sur ${progress.ablation[0].games} parties identiques.</p>
    <table>${progress.ablation.slice(1).map((r) => `<tr><td>${esc(r.name[0].toUpperCase() + r.name.slice(1))}</td><td class="n ${r.gain - r.gain_ic95 > 0 ? "ok" : ""}">${num(r.gain * 100, 1)} ± ${num(r.gain_ic95 * 100, 1)}<br><small>${r.gain - r.gain_ic95 > 0 ? "utile, prouvé" : r.gain + r.gain_ic95 < 0 ? "nuisible" : "non prouvé"}</small></td></tr>`).join("")}</table>` : ""}
    <h2>Test de cet appareil</h2><p class="dim">Joue 20 secondes de survie à 10 IA et mesure si ton téléphone suit : il faut moins de 33 ms par image.</p>
    <button class="btn" id="self">Tester cet appareil</button><p id="selfout" aria-live="polite"></p>
    <h2>Critères de validation</h2><p class="dim">${bench.games} parties par critère, sur ordinateur, avec ${bench.reaction_ms} ms de réaction. Les bots sont simples : ces chiffres ne prouvent pas un niveau professionnel.</p>
    <table><tr><th>Critère</th><th class="n">Résultat</th></tr>${bench.rows.map((r) => `<tr><td>${esc(r.name[0].toUpperCase() + r.name.slice(1))}<br><small class="dim">${target(r)}</small></td><td class="n ${r.ok ? "ok" : "ko"}">${value(r)}<br><small>${r.ok ? "atteint" : "manqué"}</small></td></tr>`).join("")}</table>
    <h2>Par mode, contre les bots</h2><div class="scroll"><table><tr><th>Mode</th><th class="n">Victoires</th><th class="n">Élim. / morts</th><th class="n">Précision</th></tr>
    ${bench.modes.map((m) => `<tr><td>${esc(SIM[m.mode])}<br><small class="dim">${esc(FOES[m.opponent])}</small></td><td class="n">${pct(m.score.rate, 1)}</td><td class="n">${num(m.arena.kills / m.arena.deaths, 1)}</td><td class="n">${pct(m.arena.hits / m.arena.attacks)}</td></tr>`).join("")}</table></div>
    <h2>Sélection apprise</h2><p>Avec le dernier choix fait par le modèle, l'équipe gagne <b>${pct(draftRep.picks.model, 1)}</b> des parties, contre <b>${pct(draftRep.picks.random, 1)}</b> avec un choix au hasard.</p>
    <table><tr><th>Mode</th><th class="n">Modèle</th><th class="n">Hasard</th></tr>${draftRep.picks.rows.map((r) => `<tr><td>${esc(SIM[r.mode])}</td><td class="n">${pct(r.model, 1)}</td><td class="n">${pct(r.random, 1)}</td></tr>`).join("")}</table>`;
  $("#self").onclick = async (e) => {
    e.target.disabled = true; const out = $("#selfout");
    try {
      call({ op: "new", mode: "survie", map: Object.keys(maps("survie"))[0], picks: Array.from({ length: 10 }, (_, i) => i % info.fighters.length), players: Array(10).fill("arena"), delay_ms: 200, seed: 7 });
      let sum = 0, worst = 0;
      const total = 600;
      for (let k = 0; k < total; k++) {
        const t = performance.now(); call({ op: "step", n: 1 }); const d = performance.now() - t;
        sum += d; worst = Math.max(worst, d);
        if (k % 30 === 29) { out.textContent = `Test en cours… ${Math.round(((k + 1) / total) * 100)} %`; await new Promise((r) => setTimeout(r)); if (!$("#selfout")) return; }
      }
      const fine = worst < 33;
      out.innerHTML = `<b class="${fine ? "ok" : "ko"}">${fine ? "Ton appareil suit sans ralentir." : "Des ralentissements sont possibles."}</b><br>Moyenne ${num(sum / total, 1)} ms par image, pire image ${num(worst, 1)} ms.`;
    } catch (err) { out.textContent = "Test impossible : " + err.message; }
    e.target.disabled = false;
  };
}

const json = (p) => fetch(p).then((r) => { if (!r.ok) throw new Error(p + " manquant"); return r.json(); });
try {
  [call, bench, draftRep, bs, progress] = await Promise.all([loadEngine(), json("data/bench.json"), json("data/draft.json"), json("data/brawlers.json"), json("data/progress.json")]);
  info = call({ op: "info" });
  go(location.hash.slice(1));
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
} catch (e) {
  view.innerHTML = `<h1>ARENA AI</h1><p>L'application n'a pas pu démarrer : ${esc(e.message)}.</p><button class="btn main" onclick="location.reload()">Réessayer</button>`;
}

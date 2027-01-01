// Affichage et commandes d'une partie du simulateur.
const COLORS = { ally: "#5cb3ff", foe: "#ff7a59", me: "#f6c445" };
const MODE_NAMES = { survie: "Survie", gemmes: "Gemmes", ballon: "Ballon", coffre: "Coffre", elimination: "Élimination" };
const TICK = 1000 / 30;

export function playArena({ call, info, req, onEnd, onClose }) {
  const map = info.maps.find((m) => m.id === req.map);
  const human = req.players[0] === "humain";
  let prev = call(req), cur = prev, acc = 0, last = 0, speed = 1, raf = 0, paused = false, focus = 0, over = false;
  const input = { mv: [0, 0], fire: null, sup: null, gadget: false };
  const cost = [];
  const root = document.createElement("div");
  root.id = "arena";
  root.innerHTML = `<canvas aria-label="Partie en cours"></canvas>
    <div id="hud"><button data-a="quit" aria-label="Quitter la partie">✕</button><div class="score"></div>
    <button data-a="pause">Pause</button>${human ? "" : '<button data-a="speed">×1</button>'}</div><div id="why"></div><div id="end" hidden></div>`;
  document.body.append(root);
  const cv = root.querySelector("canvas"), g = cv.getContext("2d"), score = root.querySelector(".score"), why = root.querySelector("#why"), end = root.querySelector("#end");

  root.addEventListener("click", (e) => {
    const b = e.target.closest("[data-a]");
    if (!b) return;
    if (b.dataset.a === "quit") close();
    if (b.dataset.a === "pause") { paused = !paused; b.textContent = paused ? "Reprendre" : "Pause"; }
    if (b.dataset.a === "speed") { speed = { 1: 2, 2: 4, 4: 1 }[speed]; b.textContent = "×" + speed; }
    if (b.dataset.a === "again") { close(); playArena({ call, info, req: { ...req, seed: (Math.random() * 1e9) | 0 }, onEnd, onClose }); }
  });
  function close() { cancelAnimationFrame(raf); removeEventListener("keydown", key); removeEventListener("keyup", key); document.removeEventListener("visibilitychange", hide); root.remove(); onClose?.(); }
  const hide = () => { if (document.hidden && !over) { paused = true; root.querySelector("[data-a=pause]").textContent = "Reprendre"; } };
  document.addEventListener("visibilitychange", hide);

  // Commandes tactiles : deux manettes, Super et gadget. Un simple appui vise l'ennemi visible le plus proche.
  const autoAim = () => {
    const u = cur.units[0];
    const near = cur.units.filter((e) => e.t !== u.t && e.alive && e.seen).map((e) => [e.x - u.x, e.y - u.y]).sort((a, b) => Math.hypot(...a) - Math.hypot(...b))[0];
    if (cur.ball && Math.hypot(cur.ball[0] - u.x, cur.ball[1] - u.y) < 0.1) return [map.w / 2 - u.x, -u.y];
    if (near) return near;
    const fixed = [...cur.crates, ...cur.safes.filter((s) => s[3] !== u.t)].map((c) => [c[0] - u.x, c[1] - u.y]).sort((a, b) => Math.hypot(...a) - Math.hypot(...b))[0];
    return fixed || [0, -1];
  };
  const pads = {};
  function pad(id, size, css, text, drag, release) {
    const el = document.createElement("div");
    el.className = "pad";
    el.style.cssText = `width:${size}px;height:${size}px;${css}`;
    el.innerHTML = `<i></i><span>${text}</span>`;
    root.append(el);
    const knob = el.firstChild;
    let id0 = null, v = [0, 0];
    knob.hidden = !drag;
    const move = (e) => {
      const r = el.getBoundingClientRect();
      v = [(e.clientX - r.left - size / 2) / (size / 2), (e.clientY - r.top - size / 2) / (size / 2)];
      const l = Math.hypot(...v);
      if (l > 1) v = v.map((x) => x / l);
      knob.style.transform = `translate(${v[0] * size * 0.3}px,${v[1] * size * 0.3}px)`;
      drag?.(v);
    };
    el.addEventListener("pointerdown", (e) => { id0 = e.pointerId; el.setPointerCapture(id0); v = [0, 0]; move(e); });
    el.addEventListener("pointermove", (e) => { if (e.pointerId === id0) move(e); });
    const up = (e) => { if (e.pointerId !== id0) return; id0 = null; knob.style.transform = ""; pads.aim = null; if (e.type === "pointerup") release?.(v); else drag?.([0, 0]); };
    el.addEventListener("pointerup", up);
    el.addEventListener("pointercancel", up);
    return el;
  }
  const range = (i, k) => { const e = info.fighters[cur.units[i].f][k]; return e.range || 1; };
  const aimed = (v, k) => (Math.hypot(...v) < 0.25 ? autoAim() : v.map((x) => x * range(0, k)));
  if (human) {
    const b = "calc(env(safe-area-inset-bottom) + ";
    pad("mv", 120, `left:18px;bottom:${b}26px)`, "", (v) => (input.mv = v), () => (input.mv = [0, 0]));
    pads.fire = pad("fire", 112, `right:16px;bottom:${b}26px)`, "", (v) => (pads.aim = [v, "attack"]), (v) => (input.fire = aimed(v, "attack")));
    pads.sup = pad("sup", 70, `right:134px;bottom:${b}20px)`, "Super", (v) => (pads.aim = [v, "super"]), (v) => (input.sup = aimed(v, "super")));
    pads.gad = pad("gad", 58, `right:36px;bottom:${b}148px)`, "Gadget", null, () => (input.gadget = true));
  }
  const keys = new Set();
  function key(e) {
    if (!human) return;
    const k = e.key.toLowerCase();
    e.type === "keydown" ? keys.add(k) : keys.delete(k);
    const d = (a, b) => (keys.has(a) || keys.has(b) ? 1 : 0);
    input.mv = [d("d", "arrowright") - d("q", "arrowleft"), d("s", "arrowdown") - d("z", "arrowup")];
    if (e.type === "keydown" && !e.repeat) { if (k === " ") input.fire = autoAim(); if (k === "e") input.sup = autoAim(); if (k === "f") input.gadget = true; }
  }
  addEventListener("keydown", key);
  addEventListener("keyup", key);

  function advance() {
    const t = performance.now();
    prev = cur;
    cur = call({ op: "step", n: 1, human: human ? input : undefined });
    cost.push(performance.now() - t);
    input.fire = input.sup = null;
    input.gadget = false;
    if (cur.outcome) finish();
  }
  function finish() {
    over = true;
    const o = cur.outcome, me = cur.units[0], solo = req.mode === "survie";
    const title = solo ? `${o.rank[0]}${o.rank[0] === 1 ? "er" : "e"} sur 10` : o.winner === null ? "Égalité" : o.winner === me.t ? "Victoire" : "Défaite";
    cost.sort((a, b) => a - b);
    const ms = cost[(cost.length * 0.5) | 0] || 0;
    const rows = cur.stats.map((s, i) => `<tr><td>${i === 0 && human ? "Toi" : info.fighters[cur.units[i].f].name}<br><span class="small" style="color:${cur.units[i].t === me.t ? COLORS.ally : COLORS.foe}">${req.players[i]}</span></td>
      <td class="n">${s.kills}/${s.deaths}</td><td class="n">${Math.round(s.damage + s.safe_damage)}</td><td class="n">${s.attacks ? Math.round((100 * s.hits) / s.attacks) : 0} %</td></tr>`).join("");
    end.innerHTML = `<div><h1>${title}</h1><p class="dim">Un pas de simulation, toutes les IA comprises : ${ms.toFixed(2)} ms sur cet appareil.</p>
      <table><tr><th>Combattant</th><th class="n">Élim./morts</th><th class="n">Dégâts</th><th class="n">Précision</th></tr>${rows}</table>
      <div class="row" style="margin-top:16px"><button class="btn" data-a="quit">Fermer</button><button class="btn main" data-a="again">Rejouer</button></div></div>`;
    end.hidden = false;
    onEnd?.({ mode: req.mode, map: req.map, human, title, win: solo ? o.rank[0] <= 3 : o.winner === me.t, stats: cur.stats[0], fighter: me.f, ms, date: Date.now() });
  }

  function draw(k) {
    const dpr = Math.min(devicePixelRatio || 1, 3), W = innerWidth, H = innerHeight;
    if (cv.width !== Math.round(W * dpr) || cv.height !== Math.round(H * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
    const lerp = (a, b) => a + (b - a) * k;
    const pos = (i) => { const a = prev.units[i], b = cur.units[i]; return Math.hypot(a.x - b.x, a.y - b.y) > 1.5 ? [b.x, b.y] : [lerp(a.x, b.x), lerp(a.y, b.y)]; };
    const top = 62, low = human ? 0 : 44;
    const fit = Math.min(W / map.w, (H - top - low) / map.h);
    const scale = human ? Math.max(fit, W / 15) : fit;
    // En spectateur, suivre un allié en vie (en solo, n'importe quel survivant).
    if (!human && !cur.units[focus].alive) { const a = cur.units.findIndex((u) => u.alive && (req.mode === "survie" || u.t === cur.units[0].t)); if (a >= 0) focus = a; }
    let ox = (W - map.w * scale) / 2, oy = top + (H - top - low - map.h * scale) / 2;
    if (human) {
      const [x, y] = pos(focus);
      const cl = (v, size, view, pad) => (size * scale < view - pad ? (view - size * scale) / 2 : Math.min(pad, Math.max(view - size * scale - pad * 3, v)));
      ox = Math.min(0, Math.max(W - map.w * scale, W / 2 - x * scale));
      oy = cl(H * 0.45 - y * scale, map.h, H, top);
    }
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.fillStyle = "#0d1a19"; g.fillRect(0, 0, W, H);
    g.translate(ox, oy); g.scale(scale, scale);
    g.fillStyle = "#d8c59a"; g.fillRect(0, 0, map.w, map.h);
    const tile = { "#": "#7a5f45", b: "#6f9f4d", w: "#5aa9b8" };
    for (let y = 0; y < map.h; y++) for (let x = 0; x < map.w; x++) {
      const t = map.tiles[y * map.w + x];
      if (tile[t]) { g.fillStyle = tile[t]; g.fillRect(x, y, 1.01, 1.01); if (t === "#") { g.fillStyle = "#97785a"; g.fillRect(x, y, 1.01, 0.72); } }
      else if ((x + y) % 2) { g.fillStyle = "#d1bd90"; g.fillRect(x, y, 1, 1); }
    }
    const disc = (x, y, r, c) => { g.fillStyle = c; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); };
    const mine = cur.units[0].t, col = (t) => (t === mine ? COLORS.ally : COLORS.foe);
    if (req.mode === "ballon") for (const [y, t] of [[-0.35, 1], [map.h, 0]]) { g.fillStyle = col(t); g.fillRect(map.w / 2 - 2.5, y, 5, 0.35); }
    for (const [x, y, hp, t] of cur.safes) { g.fillStyle = col(t); g.fillRect(x - 0.8, y - 0.8, 1.6, 1.6); g.fillStyle = "#1b1a10"; g.fillRect(x - 0.6, y - 0.12, 1.2, 0.24); g.fillStyle = "#fff"; g.fillRect(x - 0.6, y - 0.12, 1.2 * hp, 0.24); }
    for (const [x, y, hp] of cur.crates) { g.fillStyle = "#4d3420"; g.fillRect(x - 0.42, y - 0.42, 0.84, 0.84); g.fillStyle = "#f6c445"; g.fillRect(x - 0.32, y - 0.07, 0.64 * hp, 0.14); }
    for (const [x, y, kind] of cur.pickups) { g.fillStyle = kind === "Gem" ? "#a13fd1" : "#3fbf63"; g.beginPath(); g.moveTo(x, y - 0.36); g.lineTo(x + 0.3, y); g.lineTo(x, y + 0.36); g.lineTo(x - 0.3, y); g.fill(); g.lineWidth = 0.06; g.strokeStyle = "#fff"; g.stroke(); }
    for (const [fx, fy, x, y, p, r, t] of cur.lobs) { g.globalAlpha = 0.28; disc(x, y, r, col(t)); g.globalAlpha = 1; g.strokeStyle = col(t); g.lineWidth = 0.07; g.beginPath(); g.arc(x, y, r * p, 0, 7); g.stroke(); disc(fx + (x - fx) * p, fy + (y - fy) * p - Math.sin(p * Math.PI) * 1.6, 0.22, "#1b1a10"); }
    for (const [x, y, r, t, sup] of cur.shots) { disc(x, y, Math.max(r, 0.16) + 0.06, "#1b1a10"); disc(x, y, Math.max(r, 0.16), sup ? "#f6c445" : col(t)); }
    if (human && pads.aim && cur.units[0].alive) { const [v, kk] = pads.aim; const l = Math.hypot(...v); if (l > 0.25) { const [x, y] = pos(0), R = range(0, kk), f = info.fighters[cur.units[0].f][kk]; g.strokeStyle = "#ffffffaa"; g.lineWidth = 0.12; if (f.kind === "lob") { g.beginPath(); g.arc(x + v[0] * R, y + v[1] * R, f.radius, 0, 7); g.stroke(); } else { g.beginPath(); g.moveTo(x, y); g.lineTo(x + (v[0] / l) * R, y + (v[1] / l) * R); g.stroke(); } } }
    cur.units.forEach((u, i) => {
      if (!u.alive || (human && !u.seen)) return;
      const [x, y] = pos(i), c = i === 0 && human ? COLORS.me : col(u.t);
      g.globalAlpha = u.bush ? 0.6 : 1;
      if (u.sh || u.ha) disc(x, y, 0.62, u.sh ? "#ffffff88" : "#f6c44588");
      disc(x, y, 0.46, "#1b1a10"); disc(x, y, 0.4, c);
      if (u.ch >= 1) { g.strokeStyle = "#f6c445"; g.lineWidth = 0.09; g.beginPath(); g.arc(x, y, 0.52, 0, 7); g.stroke(); }
      g.fillStyle = "#1b1a10"; g.font = "800 .5px system-ui"; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(info.fighters[u.f].name[0], x, y + 0.03);
      g.globalAlpha = 1;
      g.fillStyle = "#1b1a10"; g.fillRect(x - 0.62, y - 0.95, 1.24, 0.26); g.fillStyle = c; g.fillRect(x - 0.57, y - 0.9, 1.14 * (u.hp / u.max), 0.16);
      if (u.t === mine && (human ? i === 0 : req.mode !== "survie" || i === 0)) { g.fillStyle = "#fff"; for (let a = 0; a < Math.floor(u.ammo); a++) g.fillRect(x - 0.57 + a * 0.39, y - 0.67, 0.34, 0.09); }
      const n = u.gems || u.cubes;
      if (n) { g.fillStyle = u.gems ? "#a13fd1" : "#2c8f49"; g.font = "800 .55px system-ui"; g.strokeStyle = "#fff"; g.lineWidth = 0.12; g.strokeText(n, x, y - 1.25); g.fillText(n, x, y - 1.25); }
    });
    if (cur.ball) { const b = prev.ball && Math.hypot(prev.ball[0] - cur.ball[0], prev.ball[1] - cur.ball[1]) < 2 ? prev.ball : cur.ball; disc(lerp(b[0], cur.ball[0]), lerp(b[1], cur.ball[1]) + 0.25, 0.3, "#1b1a10"); disc(lerp(b[0], cur.ball[0]), lerp(b[1], cur.ball[1]) + 0.25, 0.24, "#fff"); }
    if (req.mode === "survie" || req.mode === "elimination") { const z = cur.zone, cx = map.w / 2, cy = map.h / 2; g.fillStyle = "#6d2fa855"; const x0 = Math.max(0, cx - z), x1 = Math.min(map.w, cx + z), y0 = Math.max(0, cy - z), y1 = Math.min(map.h, cy + z); g.fillRect(0, 0, map.w, y0); g.fillRect(0, y1, map.w, map.h - y1); g.fillRect(0, y0, x0, y1 - y0); g.fillRect(x1, y0, map.w - x1, y1 - y0); }
    const s = cur.score && (mine ? [cur.score[1], cur.score[0]] : cur.score), unit = req.mode === "coffre" ? " %" : "";
    score.innerHTML = (s ? `<span style="color:${COLORS.ally}">${s[0]}${unit}</span> – <span style="color:${COLORS.foe}">${s[1]}${unit}</span>` : `${cur.units.filter((u) => u.alive).length} en jeu`) + `<div class="small">${MODE_NAMES[req.mode]} · ${Math.floor(cur.time / 60)}:${String(Math.floor(cur.time % 60)).padStart(2, "0")}${cur.count ? ` · fin dans ${cur.count[1]} s` : ""}</div>`;
    if (!human) why.textContent = cur.units[focus].why ? `${info.fighters[cur.units[focus].f].name} : ${cur.units[focus].why}` : "Équipe éliminée, réapparition…";
    else if (!cur.units[0].alive) why.textContent = req.mode === "survie" || req.mode === "elimination" ? "Éliminé" : "Réapparition…";
    else why.textContent = "";
    if (human) { const u = cur.units[0]; pads.sup.className = "pad " + (u.ch >= 1 ? "ready" : "off"); pads.gad.className = "pad " + (u.gad ? "" : "off"); pads.fire.classList.toggle("off", u.ammo < 1); }
  }
  function frame(t) {
    raf = requestAnimationFrame(frame);
    const dt = Math.min(100, t - (last || t));
    last = t;
    if (!paused && !over) {
      acc += dt * speed;
      let n = 0;
      while (acc >= TICK && n++ < 12 && !over) { advance(); acc -= TICK; }
      if (n >= 12) acc = 0;
    }
    draw(over ? 1 : Math.min(1, acc / TICK));
  }
  raf = requestAnimationFrame(frame);
}

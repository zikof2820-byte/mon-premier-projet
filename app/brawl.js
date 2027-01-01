// Conseil pour Brawl Stars. Règles de classe écrites à la main, pas des statistiques mesurées.
export const CLASSES = {
  tank: "Tank", assassin: "Assassin", artillery: "Artillerie", controller: "Contrôleur",
  support: "Soutien", damage: "Dégâts", marksman: "Tireur d'élite",
};
// Intérêt de chaque classe par mode, de -2 à 2.
export const MODES = {
  gemmes: { name: "Razzia de gemmes", team: 3, fit: { tank: 0, assassin: 0, artillery: 1, controller: 2, support: 1.5, damage: 1, marksman: 0.5 },
    needs: { control: 1.5, damage: 1, sustain: 0.5 },
    plan: ["Tiens le centre avant de chercher les éliminations.", "Un seul porteur : le joueur le plus à l'abri garde les gemmes.", "À 10 gemmes, recule avec le porteur et ne reprends pas le combat.", "Compte à rebours adverse : tous sur le porteur ennemi."] },
  ballon: { name: "Brawl Ball", team: 3, fit: { tank: 1.5, assassin: 1, artillery: -0.5, controller: 1, support: 0.5, damage: 1.5, marksman: -0.5 },
    needs: { front: 1, damage: 1.5, defense: 1 },
    plan: ["Élimine d'abord, marque pendant qu'ils réapparaissent.", "Avec le ballon tu ne tires pas : passe si tu es pressé.", "Garde toujours un joueur entre le ballon et ton but.", "Tente un tir difficile seulement si un allié couvre le retour."] },
  braquage: { name: "Braquage", team: 3, fit: { tank: 0.5, assassin: 0, artillery: 0, controller: 0.5, support: -1, damage: 2, marksman: 1 },
    needs: { damage: 2, defense: 1 },
    plan: ["Une voie libre vaut mieux qu'une élimination : tire sur le coffre.", "Reviens défendre seulement si les attaquants sont plus nombreux que vos défenseurs.", "En fin de partie, compare les coffres : devant, défends ; derrière, attaque."] },
  horsjeu: { name: "Hors-jeu", team: 3, fit: { tank: -1, assassin: 0, artillery: 1, controller: 0.5, support: 0.5, damage: 0.5, marksman: 2 },
    needs: { reach: 1.5, control: 0.5 },
    plan: ["Pas de réapparition : ta vie vaut plus que l'élimination.", "Joue à ta portée maximale et charge ton Super sans t'exposer.", "À 3 contre 2, avancez ensemble au lieu de chasser séparément."] },
  survivant: { name: "Survivant solo", team: 1, fit: { tank: 1, assassin: 1.5, artillery: -0.5, controller: 0, support: -0.5, damage: 1, marksman: 0.5 },
    needs: {},
    plan: ["Prends les caisses proches, pas celles que deux joueurs visent.", "Attaque un adversaire déjà blessé ou sans munitions.", "Quand la zone se ferme, sois déjà à l'intérieur, dos au nuage.", "Dans le top 4, laisse les autres se battre."] },
};
const ROLES = {
  tank: { front: 1, defense: 0.7 }, assassin: { front: 0.5, damage: 0.6 }, artillery: { control: 1, defense: 0.6 },
  controller: { control: 1, defense: 0.8 }, support: { sustain: 1 }, damage: { damage: 1 }, marksman: { reach: 1, damage: 0.6 },
};
const ROLE_NAMES = { front: "première ligne", defense: "défense", damage: "dégâts", control: "contrôle", sustain: "soin", reach: "longue portée" };
// Avantage de la ligne sur la colonne.
const COUNTERS = {
  tank: { assassin: 0.7, support: 0.3, damage: -0.4, marksman: -0.2, controller: -0.3 },
  assassin: { artillery: 1, marksman: 0.8, support: 0.4, controller: -0.2, damage: -0.3 },
  marksman: { controller: 0.2, damage: 0.3, support: 0.2, artillery: 0.1 },
  damage: { support: 0.2 }, artillery: { tank: 0.2, controller: 0.3, damage: 0.1 }, controller: {}, support: {},
};
const counter = (a, b) => COUNTERS[a][b] ?? -(COUNTERS[b][a] ?? 0);
const SYNERGY = { "support+tank": 0.6, "marksman+tank": 0.4, "artillery+controller": 0.3, "assassin+controller": 0.4, "assassin+support": 0.3 };

/** Analyse une grille : « # » mur, « b » buisson, « w » eau, « . » sol. */
export function analyseMap(text) {
  const rows = text.trim().split(/\s*\n\s*/).filter(Boolean);
  if (rows.length < 5 || rows.some((r) => r.length !== rows[0].length)) throw new Error("Il faut au moins 5 lignes de même longueur.");
  if (rows.some((r) => /[^#bw.]/.test(r))) throw new Error("Symboles permis : # mur, b buisson, w eau, . sol.");
  const h = rows.length, w = rows[0].length;
  const at = (x, y) => (rows[y] && rows[y][x]) || "#";
  let floor = 0, bush = 0, sight = 0;
  const choke = [];
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const c = at(x, y);
    if (c === "#" || c === "w") continue;
    floor++;
    if (c === "b") bush++;
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      let n = 0;
      while (n < 9 && at(x + dx * (n + 1), y + dy * (n + 1)) !== "#") n++;
      sight += n;
    }
    const wall = (a, b) => "#w".includes(at(a, b));
    if (x > 0 && x < w - 1 && y > 0 && y < h - 1 && ((wall(x - 1, y) && wall(x + 1, y)) || (wall(x, y - 1) && wall(x, y + 1)))) choke.push([x, y]);
  }
  if (!floor) throw new Error("La carte n'a aucune case praticable.");
  const open = sight / floor / 4 / 9, cover = bush / floor;
  return { open, bush: cover, chokes: choke, kind: open > 0.55 ? "ouverte" : open < 0.4 ? "fermée" : "mixte" };
}
export const TERRAINS = { ouverte: { open: 0.7, bush: 0.08 }, mixte: { open: 0.48, bush: 0.15 }, fermee: { open: 0.32, bush: 0.12 }, buissons: { open: 0.5, bush: 0.35 } };

function terrainFit(cls, t) {
  const o = (t.open - 0.48) * 5, b = (t.bush - 0.15) * 4;
  return { marksman: o * 1.1 - b * 0.4, artillery: -o, tank: -o * 0.7 + b * 0.9, assassin: -o * 0.6 + b, damage: 0, controller: b * 0.2, support: 0 }[cls];
}
/** Résultats personnels ramenés vers 50 % tant qu'ils sont peu nombreux. */
export function personal(history, name, mode) {
  const g = history.filter((r) => r.brawler === name && r.mode === mode);
  const wins = g.filter((r) => r.win).length;
  return { games: g.length, wins, adjust: ((wins + 5) / (g.length + 10) - 0.5) * 3 };
}
/** Classe les Brawlers possédés. Un Brawler déjà choisi ou non possédé n'est jamais proposé. */
export function recommend({ brawlers, owned, mode, terrain, allies = [], enemies = [], history = [] }) {
  const m = MODES[mode];
  const get = (n) => brawlers.find((b) => b.name === n);
  const foes = enemies.map(get).filter((e) => e?.range);
  const cls = (n) => brawlers.find((b) => b.name === n)?.class;
  const ac = allies.map(cls).filter(Boolean), ec = enemies.map(cls).filter(Boolean);
  const have = {};
  for (const c of ac) for (const [r, v] of Object.entries(ROLES[c])) have[r] = (have[r] || 0) + v;
  const taken = new Set([...allies, ...enemies]);
  return brawlers.filter((b) => owned.includes(b.name) && !taken.has(b.name)).map((b) => {
    const why = [];
    let s = m.fit[b.class];
    if (s >= 1.5) why.push(`${CLASSES[b.class]} : classe forte dans ce mode`);
    const tf = terrainFit(b.class, terrain);
    s += tf;
    if (Math.abs(tf) > 0.35) why.push(tf > 0 ? "profite du terrain" : "gêné par le terrain");
    const same = ac.filter((c) => c === b.class).length;
    s -= same * 0.8;
    if (same) why.push(`rôle déjà pris (${CLASSES[b.class].toLowerCase()})`);
    if (ac.length) for (const [r, need] of Object.entries(m.needs)) {
      const gain = Math.min(ROLES[b.class][r] || 0, Math.max(0, 1 - (have[r] || 0))) * need;
      s += gain;
      if (gain > 0.5) why.push(`apporte ce qui manque : ${ROLE_NAMES[r]}`);
    }
    for (const c of ac) s += SYNERGY[[c, b.class].sort().join("+")] || 0;
    let k = 0;
    ec.forEach((c) => (k += counter(b.class, c)));
    s += k;
    if (k >= 0.6) why.push("bon contre leur équipe");
    if (k <= -0.6) why.push("en difficulté contre leur équipe");
    // Portée réelle : compte surtout sur une carte ouverte, et face à des adversaires connus.
    if (b.range) {
      const open = Math.min(1, Math.max(0, (terrain.open - 0.35) / 0.3));
      s += (b.range - 6.5) * 0.12 * (open * 2 - 1);
      if (foes.length) {
        const edge = b.range - foes.reduce((a, e) => a + e.range, 0) / foes.length;
        s += Math.max(-0.6, Math.min(0.6, edge * 0.15 * (0.4 + 0.6 * open)));
        if (open > 0.4 && edge > 2) why.push("tire de plus loin qu'eux");
        if (open > 0.4 && edge < -3) why.push("portée courte face à eux");
      }
    }
    const p = personal(history, b.name, mode);
    s += p.adjust;
    if (p.games >= 5) why.push(`tes résultats : ${p.wins} victoires sur ${p.games}`);
    return { name: b.name, class: b.class, score: s, why };
  }).sort((a, b) => b.score - a.score || a.name.localeCompare(b.name));
}

/** Distances à tenir, d'après les portées réelles. Rien n'est dit quand une portée est inconnue. */
export function spacing(me, enemies) {
  if (!me?.range) return [];
  const n = (v) => String(Math.round(v * 10) / 10).replace(".", ",");
  return enemies.filter((e) => e?.range).map((e) => {
    const d = me.range - e.range;
    if (d > 0.7) return `${e.name} : reste entre ${n(e.range)} et ${n(me.range)} cases, tu le touches et pas lui.`;
    if (d < -0.7) return `${e.name} touche à ${n(e.range)} cases, toi à ${n(me.range)} : approche derrière un mur ou un buisson.`;
    return `${e.name} : même portée que toi (${n(e.range)} cases), l'avantage va à celui qui a ses munitions.`;
  });
}
const flat = (s) => s.toUpperCase().normalize("NFD").replace(/[^A-Z0-9]/g, "");
/** Traduit un compte importé vers les noms de l'app. Les Brawlers non reconnus sont signalés. */
export function importAccount(account, brawlers, results = []) {
  const by = new Map(brawlers.map((b) => [flat(b.name), b.name]));
  const owned = [], unknown = [];
  for (const b of account.brawlers) (by.has(flat(b.name)) ? owned : unknown).push(by.get(flat(b.name)) ?? b.name);
  const seen = new Set(results.map((r) => r.date));
  const added = account.results.filter((r) => by.has(flat(r.brawler)) && !seen.has(r.date)).map((r) => ({ ...r, brawler: by.get(flat(r.brawler)), auto: true }));
  return { owned, unknown, added, results: [...results, ...added].sort((a, b) => a.date - b.date).slice(-500) };
}

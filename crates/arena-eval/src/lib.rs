//! Parties en série, mesures et intervalles de confiance.
pub mod bench;
pub mod draft;
pub mod ladder;
pub mod tune;

use arena_ai::*;
use arena_sim::*;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Mutex;
use std::time::Instant;

/// Un joueur : type d'agent, paramètres, compétences actives, retard de réaction.
#[derive(Clone)]
pub struct Player {
    pub kind: Kind,
    pub params: Params,
    pub on: Toggles,
    pub delay: usize,
}
impl Player {
    pub fn new(kind: Kind) -> Self {
        Self { kind, params: Params::trained(), on: Toggles::default(), delay: 6 }
    }
    pub fn with(params: &Params) -> Self {
        Self { params: params.clone(), ..Self::new(Kind::Pro) }
    }
}

pub struct Match {
    pub mode: ModeKind,
    pub map: std::sync::Arc<Map>,
    pub picks: Vec<usize>,
    pub players: Vec<Player>,
    pub seed: u64,
}
pub struct Played {
    pub outcome: Outcome,
    pub stats: Vec<Stats>,
    pub digest: u64,
    pub seconds: f32,
}

/// Joue une partie. `clock` reçoit la durée de chaque décision d’ARENA, toutes versions, en microsecondes.
pub fn play(lib: &Library, m: &Match, mut clock: Option<&mut Vec<f32>>) -> Played {
    let mut w = World::new(lib.fighters.clone(), m.map.clone(), m.mode, &m.picks, m.seed).expect("partie invalide");
    let know = Know { fighters: lib.fighters.clone(), map: m.map.clone() };
    let mut agents: Vec<_> = m.players.iter().enumerate()
        .map(|(i, p)| make(p.kind, &know, &p.params, p.on, p.delay, m.seed.wrapping_mul(31).wrapping_add(i as u64)))
        .collect();
    let mut acts = vec![Action::default(); agents.len()];
    while w.outcome.is_none() {
        for i in 0..agents.len() {
            acts[i] = Action::default();
            if w.units[i].alive {
                let o = observe(&w, i);
                let t = Instant::now();
                acts[i] = agents[i].act(o);
                if let Some(c) = clock.as_deref_mut().filter(|_| matches!(m.players[i].kind, Kind::Pro | Kind::V1)) {
                    c.push(t.elapsed().as_nanos() as f32 / 1000.0);
                }
            }
        }
        w.step(&acts);
    }
    Played { outcome: w.outcome.clone().unwrap(), stats: w.units.iter().map(|u| u.stats.clone()).collect(), digest: w.digest(), seconds: w.time() }
}

/// Applique `f` à 0..n sur tous les cœurs. L'ordre des résultats est conservé.
pub fn parallel<T: Send>(n: usize, f: impl Fn(usize) -> T + Sync) -> Vec<T> {
    let next = AtomicUsize::new(0);
    let out = Mutex::new((0..n).map(|_| None).collect::<Vec<Option<T>>>());
    let cores = std::thread::available_parallelism().map_or(1, |c| c.get());
    std::thread::scope(|s| {
        for _ in 0..cores {
            s.spawn(|| loop {
                let i = next.fetch_add(1, Ordering::Relaxed);
                if i >= n {
                    break;
                }
                let r = f(i);
                out.lock().unwrap()[i] = Some(r);
            });
        }
    });
    out.into_inner().unwrap().into_iter().map(|x| x.unwrap()).collect()
}

/// Partie d'équipe équitable : mêmes compositions, côtés alternés. Rend (partie, équipe de `a`).
pub fn mirror(lib: &Library, mode: ModeKind, a: &Player, b: &Player, seed: u64) -> (Match, usize) {
    let mut r = Rng(seed ^ 0xA5A5);
    let maps = lib.maps_for(mode);
    // Deux graines consécutives : même carte, même composition, côtés inversés.
    let mut pair = Rng((seed / 2) ^ 0x5EED);
    let map = maps[pair.below(maps.len())].clone();
    let comp: Vec<usize> = (0..3).map(|_| pair.below(lib.fighters.len())).collect();
    let side = (seed % 2) as usize;
    let players = (0..6).map(|i| if i / 3 == side { a.clone() } else { b.clone() }).collect();
    (Match { mode, map, picks: [comp.clone(), comp].concat(), players, seed: r.next() }, side)
}

/// Survie solo : un joueur `a` parmi 9 autres tirés dans `others`. Il est en position 0.
pub fn solo(lib: &Library, a: &Player, others: &[Player], seed: u64) -> Match {
    let mut r = Rng(seed ^ 0x5010);
    let maps = lib.maps_for(ModeKind::Showdown);
    let map = maps[r.below(maps.len())].clone();
    let picks = (0..10).map(|_| r.below(lib.fighters.len())).collect();
    let players = (0..10).map(|i| if i == 0 { a.clone() } else { others[r.below(others.len())].clone() }).collect();
    Match { mode: ModeKind::Showdown, map, picks, players, seed: r.next() }
}

#[derive(Clone, Copy, Debug, Default, serde::Serialize)]
pub struct Score {
    pub games: usize,
    pub wins: usize,
    pub draws: usize,
    /// Taux de victoire strict (une égalité n'est pas une victoire).
    pub rate: f32,
    pub low: f32,
    pub high: f32,
}
/// Intervalle de Wilson à 95 %.
pub fn wilson(k: f32, n: f32) -> (f32, f32) {
    if n == 0.0 {
        return (0.0, 1.0);
    }
    let z = 1.96f32;
    let p = k / n;
    let d = 1.0 + z * z / n;
    let c = p + z * z / (2.0 * n);
    let h = z * (p * (1.0 - p) / n + z * z / (4.0 * n * n)).sqrt();
    ((c - h) / d, (c + h) / d)
}
impl Score {
    pub fn of(res: &[Option<bool>]) -> Self {
        let wins = res.iter().filter(|r| **r == Some(true)).count();
        let draws = res.iter().filter(|r| r.is_none()).count();
        let (low, high) = wilson(wins as f32, res.len() as f32);
        Self { games: res.len(), wins, draws, rate: wins as f32 / res.len().max(1) as f32, low, high }
    }
}

/// `a` contre `b` sur `n` parties. Rend le score de `a` et les statistiques cumulées des deux camps.
pub fn versus(lib: &Library, mode: ModeKind, a: &Player, b: &Player, n: usize, seed0: u64) -> (Score, [Stats; 2]) {
    let res = parallel(n, |i| {
        let (m, side) = mirror(lib, mode, a, b, seed0 + i as u64);
        let g = play(lib, &m, None);
        (g.outcome.winner.map(|w| w as usize == side), side, g.stats)
    });
    let mut sum = [Stats::default(), Stats::default()];
    for (_, side, st) in &res {
        for (i, s) in st.iter().enumerate() {
            add(&mut sum[(i / 3 != *side) as usize], s);
        }
    }
    (Score::of(&res.iter().map(|r| r.0).collect::<Vec<_>>()), sum)
}
pub fn add(a: &mut Stats, b: &Stats) {
    a.attacks += b.attacks;
    a.hits += b.hits;
    a.damage += b.damage;
    a.taken += b.taken;
    a.healed += b.healed;
    a.kills += b.kills;
    a.deaths += b.deaths;
    a.supers += b.supers;
    a.gadgets += b.gadgets;
    a.cubes += b.cubes;
    a.gems += b.gems;
    a.goals += b.goals;
    a.safe_damage += b.safe_damage;
}
pub fn accuracy(s: &Stats) -> f32 {
    s.hits as f32 / s.attacks.max(1) as f32
}

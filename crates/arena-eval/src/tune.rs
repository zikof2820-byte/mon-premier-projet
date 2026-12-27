//! Entraînement : stratégie évolutive sur les paramètres, contre les bots et les versions passées.
use crate::*;
use serde_json::{json, Value};

/// Graines d'entraînement, jamais utilisées pour valider.
pub const TRAIN: u64 = 1_000_000_000;

const SLOTS: [ModeKind; 5] = [ModeKind::Gems, ModeKind::Ball, ModeKind::Heist, ModeKind::Knockout, ModeKind::Showdown];

/// Valeur d'un jeu de paramètres : moyenne des cinq modes, sur des graines communes à tous les candidats.
pub fn fitness(lib: &Library, p: &Params, rivals: &[Player], per_mode: usize, seed: u64) -> f32 {
    let me = Player::with(p);
    let v = parallel(per_mode * SLOTS.len(), |i| {
        let mode = SLOTS[i % SLOTS.len()];
        let s = seed + (i / SLOTS.len()) as u64;
        let foe = &rivals[(i / SLOTS.len() / 2) % rivals.len()];
        if mode == ModeKind::Showdown {
            let g = play(lib, &solo(lib, &me, rivals, s), None);
            return (10.0 - g.outcome.rank[0] as f32) / 9.0;
        }
        let (m, side) = mirror(lib, mode, &me, foe, s);
        let g = play(lib, &m, None);
        let win = g.outcome.winner.map_or(0.4, |w| (w as usize == side) as u8 as f32);
        // Petit signal continu pour départager deux candidats au même nombre de victoires.
        let kd: f32 = g.stats.iter().enumerate().map(|(i, s)| if i / 3 == side { s.kills as f32 } else { -(s.kills as f32) }).sum();
        win + 0.25 * (kd / 8.0).tanh()
    });
    v.iter().sum::<f32>() / v.len() as f32
}

/// Gradient estimé par paires opposées : chaque variation est jouée dans les deux sens, sur les mêmes graines.
pub fn train(lib: &Library, start: &Params, gens: usize, pairs: usize, per_mode: usize, seed: u64, save: impl Fn(&Params, &[Value])) {
    // Surtout des adversaires de niveau proche : contre des bots simples, tout le monde gagne et rien ne s'apprend.
    let v1 = Player::new(Kind::V1);
    let (fast, faster) = (Player { delay: 3, ..v1.clone() }, Player { delay: 1, ..v1 });
    let rivals = [Player::with(start), fast, Player::with(start), faster];
    let scale: Vec<f32> = Params::default().to_vec().iter().map(|s| s.abs().max(0.05)).collect();
    let mut x: Vec<f32> = start.to_vec().iter().zip(&scale).map(|(v, s)| v / s).collect();
    let (mut m, mut avg) = (vec![0.0f32; x.len()], x.clone());
    let mut r = Rng(seed);
    let mut log = vec![];
    let params = |x: &[f32]| Params::from_vec(&x.iter().zip(&scale).map(|(v, s)| (v * s).max(0.0)).collect::<Vec<_>>());
    let sigma = 0.12;
    for g in 0..gens {
        let mut grad = vec![0.0f32; x.len()];
        let mut level = 0.0;
        for k in 0..pairs {
            // Des graines neuves à chaque paire, communes à ses deux côtés.
            let s = TRAIN + seed * 10_000_000 + ((g * pairs + k) * per_mode) as u64;
            let e: Vec<f32> = x.iter().map(|_| r.gauss()).collect();
            let side = |d: f32| fitness(lib, &params(&x.iter().zip(&e).map(|(v, e)| v + d * e).collect::<Vec<_>>()), &rivals, per_mode, s);
            let (up, down) = (side(sigma), side(-sigma));
            level += (up + down) / (2 * pairs) as f32;
            grad.iter_mut().zip(&e).for_each(|(g, e)| *g += (up - down) * e / pairs as f32);
        }
        // Pas de longueur fixe dans la direction moyenne récente, décroissant avec le temps.
        m.iter_mut().zip(&grad).for_each(|(m, g)| *m = 0.8 * *m + 0.2 * g);
        let norm = m.iter().map(|v| v * v).sum::<f32>().sqrt().max(1e-6);
        let step = 0.03 * (x.len() as f32).sqrt() * (1.0 - 0.7 * g as f32 / gens as f32);
        x.iter_mut().zip(&m).for_each(|(x, m)| *x = (*x + step * m / norm).max(0.0));
        avg.iter_mut().zip(&x).for_each(|(a, x)| *a += 0.15 * (x - *a));
        println!("génération {g} : niveau moyen {level:.4}");
        log.push(json!({"generation": g, "level": level}));
        save(&params(&avg), &log);
    }
}

/// Règle de promotion : battre l'actuelle, borne basse à 95 % au-dessus de 50 %, sur des graines de validation.
pub fn promote(lib: &Library, new: &Params, old: &Params, n: usize) -> (bool, Value) {
    let modes = [ModeKind::Gems, ModeKind::Ball, ModeKind::Heist, ModeKind::Knockout];
    let mut all = vec![];
    let mut detail = vec![];
    for m in modes {
        let (a, b) = (Player::with(new), Player::with(old));
        let res: Vec<Option<bool>> = parallel(n / 4, |i| {
            let (g, side) = mirror(lib, m, &a, &b, 500_000 + i as u64);
            play(lib, &g, None).outcome.winner.map(|w| w as usize == side)
        });
        let s = Score::of(&res);
        println!("  {} : {} victoires, {} égalités sur {}", m.id(), s.wins, s.draws, s.games);
        detail.push(json!({"mode": m.id(), "score": s}));
        all.extend(res);
    }
    // Les égalités ne départagent personne : elles sont écartées du taux.
    let decided: Vec<_> = all.iter().filter(|r| r.is_some()).copied().collect();
    let s = Score::of(&decided);
    println!("nouvelle contre actuelle : {:.3} [{:.3} ; {:.3}] sur {} parties décidées", s.rate, s.low, s.high, s.games);
    (s.low > 0.5, json!({"overall": s, "modes": detail, "draws": all.len() - decided.len()}))
}

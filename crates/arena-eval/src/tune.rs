//! Entraînement : stratégie évolutive sur les paramètres, contre les bots et les versions passées.
use crate::*;
use serde_json::{json, Value};

/// Graines d'entraînement, jamais utilisées pour valider.
pub const TRAIN: u64 = 1_000_000_000;

/// Valeur d'un jeu de paramètres : moyenne des cinq modes, sur des graines communes à tous les candidats.
pub fn fitness(lib: &Library, p: &Params, rivals: &[Player], per_mode: usize, seed: u64) -> f32 {
    let me = Player::with(p);
    let v = parallel(per_mode * 5, |i| {
        let mode = ModeKind::ALL[i % 5];
        let s = seed + (i / 5) as u64;
        let foe = &rivals[(i / 10) % rivals.len()];
        if mode == ModeKind::Showdown {
            let g = play(lib, &solo(lib, &me, rivals, s), None);
            return (10.0 - g.outcome.rank[0] as f32) / 9.0;
        }
        let (m, side) = mirror(lib, mode, &me, foe, s);
        let g = play(lib, &m, None);
        let win = g.outcome.winner.map_or(0.4, |w| (w as usize == side) as u8 as f32);
        // Petit signal continu pour départager deux candidats au même nombre de victoires.
        let kd: f32 = g.stats.iter().enumerate().map(|(i, s)| if i / 3 == side { s.kills as f32 } else { -(s.kills as f32) }).sum();
        win + 0.1 * (kd / 8.0).tanh()
    });
    v.iter().sum::<f32>() / v.len() as f32
}

pub fn train(lib: &Library, gens: usize, pop: usize, per_mode: usize, seed: u64) -> (Params, Vec<Value>) {
    let champion = Params::trained();
    let rivals = [Player::new(Kind::Rusher), Player::with(&champion), Player::with(&champion), Player::new(Kind::Ranged), Player::with(&Params::default())];
    let mut mean: Vec<f32> = champion.to_vec();
    let scale: Vec<f32> = Params::default().to_vec();
    let mut sigma = vec![0.25f32; mean.len()];
    let mut r = Rng(seed);
    let mut log = vec![];
    for g in 0..gens {
        let s = TRAIN + seed * 1_000_000 + (g * per_mode) as u64;
        let mut c: Vec<(f32, Vec<f32>)> = (0..pop).map(|k| {
            let v: Vec<f32> = mean.iter().zip(&scale).zip(&sigma)
                .map(|((m, s), q)| if k == 0 { *m } else { (m + s * q * r.gauss()).max(0.0) }).collect();
            (fitness(lib, &Params::from_vec(&v), &rivals, per_mode, s), v)
        }).collect();
        let base = c[0].0;
        c.sort_by(|a, b| b.0.total_cmp(&a.0));
        let best = c[0].0;
        let elite = &c[..(pop / 4).max(2)];
        for j in 0..mean.len() {
            let m = elite.iter().map(|e| e.1[j]).sum::<f32>() / elite.len() as f32;
            let sd = (elite.iter().map(|e| (e.1[j] - m).powi(2)).sum::<f32>() / elite.len() as f32).sqrt() / scale[j];
            mean[j] += 0.7 * (m - mean[j]);
            sigma[j] = (0.6 * sigma[j] + 0.4 * sd).max(0.04);
        }
        println!("génération {g} : moyenne courante {base:.4}, meilleur candidat {best:.4}");
        log.push(json!({"generation": g, "current": base, "best": best}));
    }
    (Params::from_vec(&mean), log)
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

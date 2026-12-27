//! Échelle d'adversaires de difficulté croissante, pour mesurer avant et après un entraînement.
use crate::*;
use serde_json::{json, Value};

/// Graines réservées à l'échelle, distinctes de l'entraînement et du réglage.
pub const SEED: u64 = 40_000;
pub const TEAM: [ModeKind; 4] = [ModeKind::Gems, ModeKind::Ball, ModeKind::Heist, ModeKind::Knockout];

pub fn rungs() -> Vec<(&'static str, Player)> {
    let fast = Player { delay: 0, ..Player::new(Kind::V1) };
    vec![
        ("1. Bot aléatoire", Player::new(Kind::Random)),
        ("2. Bot fonceur", Player::new(Kind::Rusher)),
        ("3. Bot à distance", Player::new(Kind::Ranged)),
        ("4. Bot tacticien", Player::new(Kind::Tactic)),
        ("5. ARENA v1", Player::new(Kind::V1)),
        ("6. ARENA v1, réaction 100 ms", Player { delay: 3, ..fast.clone() }),
        ("7. ARENA v1, réaction immédiate", fast),
    ]
}

/// `n` parties par mode et par niveau. Une égalité compte pour une demi-victoire.
pub fn run(lib: &Library, who: &Player, n: usize) -> Value {
    let mut out = vec![];
    for (name, foe) in rungs() {
        let mut modes = vec![];
        let (mut pts, mut games) = (0.0, 0.0);
        for m in TEAM {
            let (s, st) = versus(lib, m, who, &foe, n, SEED);
            pts += s.wins as f32 + 0.5 * s.draws as f32;
            games += n as f32;
            modes.push(json!({"mode": m.id(), "points": (s.wins as f32 + 0.5 * s.draws as f32) / n as f32, "wins": s.wins, "draws": s.draws,
                "accuracy": accuracy(&st[0]), "foe_accuracy": accuracy(&st[1]), "kd": st[0].kills as f32 / st[0].deaths.max(1) as f32}));
        }
        let rank = parallel(n, |i| play(lib, &solo(lib, who, &[foe.clone()], SEED + i as u64), None).outcome.rank[0] as f32).iter().sum::<f32>() / n as f32;
        let (lo, hi) = wilson(pts, games);
        let by: Vec<String> = modes.iter().map(|m| format!("{} {:.0}", m["mode"].as_str().unwrap(), m["points"].as_f64().unwrap() * 100.0)).collect();
        println!("{name:36} {:.1} % [{:.1} ; {:.1}]  {}  rang solo {rank:.2}", pts / games * 100.0, lo * 100.0, hi * 100.0, by.join(" "));
        out.push(json!({"name": name, "points": pts / games, "ic95": [lo, hi], "games": games, "modes": modes, "solo_rank": rank}));
    }
    json!(out)
}

/// Apport de chaque compétence : l'IA complète contre la v1, puis la même avec une compétence coupée.
/// Mêmes graines pour toutes les lignes, distinctes de l'entraînement et du réglage.
pub fn ablate(lib: &Library, n: usize) -> Value {
    let full = Player::new(Kind::Pro);
    let cut = |f: fn(&mut arena_ai::Toggles)| { let mut p = full.clone(); f(&mut p.on); p };
    let rows = [
        ("IA complète", full.clone()),
        ("sans esquive", cut(|t| t.dodge = false)),
        ("sans visée anticipée", cut(|t| t.lead = false)),
        ("sans Super ni gadgets", cut(|t| t.power = false)),
        ("sans adaptation à l'adversaire", cut(|t| t.adapt = false)),
        ("sans jeu d'équipe", cut(|t| t.team = false)),
    ];
    let v1 = Player::new(Kind::V1);
    let mut base: Vec<f32> = vec![];
    json!(rows.iter().map(|(name, p)| {
        let mut pts: Vec<f32> = vec![];
        for m in TEAM {
            pts.extend(parallel(n, |i| {
                let (g, side) = mirror(lib, m, p, &v1, 60_000 + i as u64);
                play(lib, &g, None).outcome.winner.map_or(0.5, |w| (w as usize == side) as u8 as f32)
            }));
        }
        let k = pts.len() as f32;
        let rate = pts.iter().sum::<f32>() / k;
        if base.is_empty() { base = pts.clone(); }
        // Écart apparié : chaque partie est comparée à la même partie de l'IA complète.
        let d: Vec<f32> = base.iter().zip(&pts).map(|(a, b)| a - b).collect();
        let mean = d.iter().sum::<f32>() / k;
        let err = 1.96 * (d.iter().map(|x| (x - mean).powi(2)).sum::<f32>() / k / k).sqrt();
        println!("{name:32} {:.1} %   apport {:+.1} ± {:.1} points", rate * 100.0, mean * 100.0, err * 100.0);
        json!({"name": name, "points": rate, "gain": mean, "gain_ic95": err, "games": k})
    }).collect::<Vec<_>>())
}

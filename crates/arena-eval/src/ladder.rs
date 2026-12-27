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

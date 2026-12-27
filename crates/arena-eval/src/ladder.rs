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

/// Face-à-face V2 contre V1 : mêmes combattants des deux côtés, côtés alternés, graines neuves.
/// Le témoin V1 contre V1 joue les mêmes graines : il doit donner environ 50 %.
pub fn compare(lib: &Library, n: usize) -> Value {
    const FRESH: u64 = 90_000;
    let (v2, v1) = (Player::new(Kind::Pro), Player::new(Kind::V1));
    let team = |who: &Player| {
        let mut rows = vec![];
        for m in TEAM {
            let games: Vec<(Played, usize, String, Vec<usize>)> = parallel(n, |i| {
                let (g, side) = mirror(lib, m, who, &v1, FRESH + i as u64);
                (play(lib, &g, None), side, g.map.name.clone(), g.picks.clone())
            });
            rows.push((m, games));
        }
        rows
    };
    let summary = |rows: &[(ModeKind, Vec<(Played, usize, String, Vec<usize>)>)]| {
        let (mut all, mut maps, mut picks) = (vec![], std::collections::BTreeMap::new(), std::collections::BTreeMap::new());
        let (mut pts, mut total) = (0.0, 0.0);
        for (m, games) in rows {
            let (mut w, mut d) = (0, 0);
            let mut s = [Stats::default(), Stats::default()];
            let mut secs = 0.0;
            for (g, side, map, pick) in games {
                let p = g.outcome.winner.map_or(0.5, |x| (x as usize == *side) as u8 as f32);
                w += (p == 1.0) as usize;
                d += (p == 0.5) as usize;
                secs += g.seconds;
                for (i, st) in g.stats.iter().enumerate() {
                    add(&mut s[(i / 3 != *side) as usize], st);
                    if i / 3 == *side {
                        let e: &mut (f32, f32, u32, u32) = picks.entry(lib.fighters[pick[i]].name.clone()).or_default();
                        *e = (e.0 + p, e.1 + 1.0, e.2 + st.kills, e.3 + st.deaths);
                    }
                }
                let e: &mut (f32, f32) = maps.entry(map.clone()).or_default();
                *e = (e.0 + p, e.1 + 1.0);
            }
            let k = games.len() as f32;
            let score = w as f32 + 0.5 * d as f32;
            pts += score;
            total += k;
            let (lo, hi) = wilson(score, k);
            println!("  {:12} {w} gagnées, {d} nulles, {} perdues : {:.1} % [{:.1} ; {:.1}]", m.id(), games.len() - w - d, score / k * 100.0, lo * 100.0, hi * 100.0);
            let side = |s: &Stats| json!({"precision": accuracy(s), "elim_par_partie": s.kills as f32 / k, "morts_par_partie": s.deaths as f32 / k, "degats_par_partie": s.damage / k,
                "attaques_par_partie": s.attacks as f32 / k, "supers_par_partie": s.supers as f32 / k, "gadgets_par_partie": s.gadgets as f32 / k, "buts": s.goals, "degats_coffre_par_partie": s.safe_damage / k});
            all.push(json!({"mode": m.id(), "wins": w, "draws": d, "losses": games.len() - w - d, "points": score / k, "ic95": [lo, hi], "secondes": secs / k, "nous": side(&s[0]), "eux": side(&s[1])}));
        }
        let (lo, hi) = wilson(pts, total);
        println!("  ENSEMBLE {:.1} % [{:.1} ; {:.1}] sur {total}", pts / total * 100.0, lo * 100.0, hi * 100.0);
        json!({"points": pts / total, "ic95": [lo, hi], "games": total, "modes": all,
            "maps": maps.iter().map(|(k, v): (&String, &(f32, f32))| json!({"map": k, "points": v.0 / v.1, "games": v.1})).collect::<Vec<_>>(),
            "fighters": picks.iter().map(|(k, v): (&String, &(f32, f32, u32, u32))| json!({"name": k, "points": v.0 / v.1, "kd": v.2 as f32 / v.3.max(1) as f32})).collect::<Vec<_>>()})
    };
    println!("V2 contre V1");
    let new = summary(&team(&v2));
    println!("Témoin : V1 contre V1");
    let control = summary(&team(&v1));
    // Survie : une seule IA testée contre neuf V1. Au hasard, le rang moyen serait 5,5.
    let solo_run = |who: &Player| {
        let r = parallel(n, |i| play(lib, &solo(lib, who, &[v1.clone()], FRESH + i as u64), None).outcome.rank[0] as f32);
        let k = n as f32;
        let mean = r.iter().sum::<f32>() / k;
        let ci = 1.96 * (r.iter().map(|x| (x - mean).powi(2)).sum::<f32>() / k / k).sqrt();
        let first = r.iter().filter(|x| **x == 1.0).count() as f32 / k;
        println!("  rang moyen {mean:.2} ± {ci:.2}, premier {:.1} %", first * 100.0);
        json!({"rank": mean, "ic95": ci, "first": first})
    };
    println!("Survie contre neuf V1 : V2, puis V1");
    let survival = [solo_run(&v2), solo_run(&v1)];
    // Temps de décision, sur un seul fil.
    let time = |who: &Player| {
        let mut t = vec![];
        for i in 0..12 {
            play(lib, &mirror(lib, TEAM[i % 4], who, who, FRESH + i as u64).0, Some(&mut t));
        }
        t.sort_by(f32::total_cmp);
        let q = |p: f32| t[((t.len() - 1) as f32 * p) as usize];
        println!("  décision : médiane {:.0} µs, 99e centile {:.0} µs", q(0.5), q(0.99));
        json!({"median_us": q(0.5), "p99_us": q(0.99)})
    };
    let speed = [time(&v2), time(&v1)];
    json!({"v2": new, "control": control, "survival": {"v2": survival[0], "v1": survival[1]}, "decision": {"v2": speed[0], "v1": speed[1]}})
}

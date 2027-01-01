//! Validation : seuils fixés dans le document de conception, avant toute mesure.
use crate::*;
use serde_json::{json, Value};

/// Graines réservées à la validation. L'entraînement commence à 1_000_000_000.
pub const VALID: u64 = 10_000;

fn row(name: &str, value: f32, target: f32, at_least: bool, detail: Value) -> Value {
    let ok = if at_least { value >= target } else { value <= target };
    println!("{} {name} : {value:.3} (seuil {} {target})  {detail}", if ok { "OK    " } else { "MANQUÉ" }, if at_least { ">=" } else { "<=" });
    json!({"name": name, "value": value, "target": target, "at_least": at_least, "ok": ok, "detail": detail})
}

pub fn run(lib: &Library, n: usize) -> Value {
    let pro = Player::new(Kind::Pro);
    let (rush, dist) = (Player::new(Kind::Rusher), Player::new(Kind::Ranged));
    let mut rows = vec![];
    let mut modes = vec![];
    for mode in [ModeKind::Gems, ModeKind::Ball, ModeKind::Heist, ModeKind::Knockout] {
        for b in [&rush, &dist] {
            let (s, st) = versus(lib, mode, &pro, b, n, VALID);
            let d = json!({"ic95": [s.low, s.high], "draws": s.draws, "precision": accuracy(&st[0]), "precision_adverse": accuracy(&st[1]),
                "kills": st[0].kills, "deaths": st[0].deaths});
            rows.push(row(&format!("{} contre {}", mode.id(), b.kind.id()), s.rate, 0.75, true, d));
            modes.push(json!({"mode": mode.id(), "opponent": b.kind.id(), "score": s, "arena": st[0], "bot": st[1]}));
        }
    }
    let ranks: Vec<f32> = parallel(n, |i| play(lib, &solo(lib, &pro, &[rush.clone(), dist.clone()], VALID + i as u64), None).outcome.rank[0] as f32);
    let mean = ranks.iter().sum::<f32>() / n as f32;
    let sd = (ranks.iter().map(|r| (r - mean).powi(2)).sum::<f32>() / n as f32).sqrt();
    let ci = 1.96 * sd / (n as f32).sqrt();
    let first = ranks.iter().filter(|r| **r == 1.0).count() as f32 / n as f32;
    rows.push(row("survie : classement moyen sur 10", mean, 3.0, false, json!({"ic95": [mean - ci, mean + ci], "premier": first})));

    // Apport de chaque compétence, en élimination (aucune cible fixe ne fausse la précision).
    let mut off = pro.clone();
    off.on.dodge = false;
    let hit = |p: &Player| accuracy(&versus(lib, ModeKind::Knockout, p, &dist, n, VALID).1[1]);
    let (with, without) = (hit(&pro), hit(&off));
    rows.push(row("esquive : baisse de la précision adverse", 1.0 - with / without, 0.25, true, json!({"avec": with, "sans": without})));
    let mut off = pro.clone();
    off.on.lead = false;
    let hit = |p: &Player, foe: &Player| accuracy(&versus(lib, ModeKind::Knockout, p, foe, n, VALID).1[0]);
    // Seuil jugé sur des cibles mobiles qui n'attaquent pas ; le chiffre en match est donné à côté.
    let walker = Player::new(Kind::Walker);
    let (with, without) = (hit(&pro, &walker), hit(&off, &walker));
    let (mw, mo) = (hit(&pro, &dist), hit(&off, &dist));
    rows.push(row("visée anticipée : gain sur cible mobile", with / without - 1.0, 0.2, true,
        json!({"avec": with, "sans": without, "gain_en_match_contre_distance": mw / mo - 1.0})));

    // Temps de décision, sur un seul fil pour ne pas mesurer l'attente.
    let mut t = vec![];
    for i in 0..12 {
        let mode = ModeKind::ALL[i % 5];
        let m = if mode == ModeKind::Showdown { solo(lib, &pro, &[pro.clone()], VALID + i as u64) } else { mirror(lib, mode, &pro, &pro, VALID + i as u64).0 };
        play(lib, &m, Some(&mut t));
    }
    t.sort_by(f32::total_cmp);
    let q = |p: f32| t[((t.len() - 1) as f32 * p) as usize];
    rows.push(row("temps de décision, 99e centile (µs)", q(0.99), 1000.0, false, json!({"median": q(0.5), "max": q(1.0), "decisions": t.len()})));

    let k = n.min(200);
    let same = parallel(k, |i| {
        let mode = ModeKind::ALL[i % 5];
        let m = if mode == ModeKind::Showdown { solo(lib, &pro, &[pro.clone()], VALID + i as u64) } else { mirror(lib, mode, &pro, &pro, VALID + i as u64).0 };
        play(lib, &m, None).digest == play(lib, &m, None).digest
    });
    let share = same.iter().filter(|x| **x).count() as f32 / k as f32;
    rows.push(row("parties rejouées à l'identique", share, 1.0, true, json!({"parties": k})));
    json!({"games": n, "reaction_ms": 200, "rows": rows, "modes": modes})
}

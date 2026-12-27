use arena_eval::*;
use arena_sim::Library;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = std::env::args().collect();
    let lib = Library::load()?;
    let n = args.get(2).map(|s| s.parse::<usize>()).transpose()?;
    match args.get(1).map(String::as_str) {
        Some("bench") => {
            let r = bench::run(&lib, n.unwrap_or(1000));
            if let Some(path) = args.get(3) {
                std::fs::write(path, serde_json::to_string_pretty(&r)?)?;
            }
        }
        // mode <parties> <mode> [paramètres.json] : un seul mode contre les deux bots, graines hors validation.
        Some("mode") => {
            let mode = args.get(3).and_then(|m| arena_sim::ModeKind::parse(m)).ok_or("mode inconnu")?;
            let mut me = Player::new(arena_ai::Kind::Pro);
            if let Some(f) = args.get(4) {
                me.params = arena_ai::Params::from_json(&std::fs::read_to_string(f).unwrap_or(f.clone()))?;
            }
            if mode == arena_sim::ModeKind::Showdown {
                let bots = [Player::new(arena_ai::Kind::Rusher), Player::new(arena_ai::Kind::Ranged)];
                let k = n.unwrap_or(200);
                let r = parallel(k, |i| play(&lib, &solo(&lib, &me, &bots, 700_000 + i as u64), None).outcome.rank[0] as f32);
                println!("classement moyen {:.3}, premier {:.3}", r.iter().sum::<f32>() / k as f32, r.iter().filter(|x| **x == 1.0).count() as f32 / k as f32);
                return Ok(());
            }
            for k in [arena_ai::Kind::Rusher, arena_ai::Kind::Ranged] {
                let (s, st) = versus(&lib, mode, &me, &Player::new(k), n.unwrap_or(200), 700_000);
                println!("{:9} {:.3} [{:.3};{:.3}] nuls {} buts {}-{} k/d {}-{}", k.id(), s.rate, s.low, s.high, s.draws, st[0].goals, st[1].goals, st[0].kills, st[0].deaths);
            }
        }
        // Précision par combattant, avec et sans anticipation.
        Some("aim") => {
            let mut off = Player::new(arena_ai::Kind::Pro);
            off.on.lead = false;
            let on = Player::new(arena_ai::Kind::Pro);
            let foe = Player::new(arena_ai::Kind::Ranged);
            for (f, d) in lib.fighters.iter().enumerate() {
                let acc = |p: &Player| {
                    let st = parallel(n.unwrap_or(60), |i| {
                        let (mut m, side) = mirror(&lib, arena_sim::ModeKind::Knockout, p, &foe, bench::VALID + i as u64);
                        for k in 0..3 { m.picks[side * 3 + k] = f; }
                        let mut s = arena_sim::Stats::default();
                        play(&lib, &m, None).stats[side * 3..side * 3 + 3].iter().for_each(|x| add(&mut s, x));
                        s
                    });
                    let mut s = arena_sim::Stats::default();
                    st.iter().for_each(|x| add(&mut s, x));
                    (accuracy(&s), s.attacks)
                };
                println!("{:9} avec {:?}  sans {:?}", d.name, acc(&on), acc(&off));
            }
        }
        // train <générations> <candidat.json> [population] [parties par mode] [graine]
        Some("train") => {
            let num = |i: usize, d: usize| args.get(i).and_then(|s| s.parse().ok()).unwrap_or(d);
            let (p, _) = tune::train(&lib, n.unwrap_or(15), num(4, 16), num(5, 30), num(6, 1) as u64);
            std::fs::write(args.get(3).ok_or("chemin du candidat manquant")?, serde_json::to_string_pretty(&p)?)?;
        }
        // promote <parties> <candidat.json> <actuel.json>
        Some("promote") => {
            let read = |i: usize| -> Result<_, Box<dyn std::error::Error>> { Ok(arena_ai::Params::from_json(&std::fs::read_to_string(args.get(i).ok_or("fichier manquant")?)?)?) };
            let (ok, d) = tune::promote(&lib, &read(3)?, &read(4)?, n.unwrap_or(2000));
            println!("{}", if ok { "PROMUE" } else { "REJETÉE" });
            if let Some(path) = args.get(5) {
                std::fs::write(path, serde_json::to_string_pretty(&serde_json::json!({"promoted": ok, "result": d}))?)?;
            }
        }
        // draft <parties par mode> <modèle.json> <rapport.json>
        Some("draft") => {
            let n = n.unwrap_or(3000);
            let (m, a) = draft::learn(&lib, n);
            let c = draft::check(&lib, &m, (n / 4).max(100));
            std::fs::write(args.get(3).ok_or("chemin du modèle manquant")?, serde_json::to_string(&m)?)?;
            std::fs::write(args.get(4).ok_or("chemin du rapport manquant")?, serde_json::to_string_pretty(&serde_json::json!({"train_games_per_mode": n, "holdout": a, "picks": c}))?)?;
        }
        _ => eprintln!("usage : arena-eval bench [parties] [rapport.json] | train | promote | mode | aim | draft"),
    }
    Ok(())
}

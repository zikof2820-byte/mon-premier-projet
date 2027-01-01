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
        // ladder <parties par mode> <arena|arena-v1> [rapport.json]
        Some("ladder") => {
            let who = args.get(3).and_then(|k| arena_ai::Kind::parse(k)).unwrap_or(arena_ai::Kind::Pro);
            let r = ladder::run(&lib, &Player::new(who), n.unwrap_or(100));
            if let Some(path) = args.get(4) {
                std::fs::write(path, serde_json::to_string_pretty(&r)?)?;
            }
        }
        // null <parties> <graine> : V1 contre V1 en élimination, pour vérifier que le banc est équitable
        Some("null") => {
            let v1 = Player::new(arena_ai::Kind::V1);
            let (k, seed) = (n.unwrap_or(1000), args.get(3).and_then(|a| a.parse().ok()).unwrap_or(90_000u64));
            let r = parallel(k, |i| {
                let (g, side) = mirror(&lib, arena_sim::ModeKind::Knockout, &v1, &v1, seed + i as u64);
                (side, play(&lib, &g, None).outcome.winner.map(|w| w as usize))
            });
            let count = |f: &dyn Fn(&(usize, Option<usize>)) -> bool| r.iter().filter(|x| f(x)).count();
            println!("graine {seed} : camp testé {}/{k} ; bleu gagne {} fois (testé bleu {}, testé rouge {})",
                count(&|x| x.1 == Some(x.0)), count(&|x| x.1 == Some(0)), count(&|x| x.0 == 0 && x.1 == Some(0)), count(&|x| x.0 == 1 && x.1 == Some(1)));
        }
        // compare <parties par mode> [rapport.json] : V2 contre V1
        Some("compare") => {
            let r = ladder::compare(&lib, n.unwrap_or(500));
            if let Some(path) = args.get(3) {
                std::fs::write(path, serde_json::to_string_pretty(&r)?)?;
            }
        }
        // ablate <parties par mode> [rapport.json]
        Some("ablate") => {
            let r = ladder::ablate(&lib, n.unwrap_or(150));
            if let Some(path) = args.get(3) {
                std::fs::write(path, serde_json::to_string_pretty(&r)?)?;
            }
        }
        // duel <parties par mode> [paramètres.json] : contre la v1, graines de réglage.
        Some("duel") => {
            let mut me = Player::new(arena_ai::Kind::Pro);
            for a in args.iter().skip(3) {
                match a.as_str() {
                    "-esquive" => me.on.dodge = false,
                    "-anticipation" => me.on.lead = false,
                    "-adaptation" => me.on.adapt = false,
                    "-equipe" => me.on.team = false,
                    "-pouvoirs" => me.on.power = false,
                    f => me.params = arena_ai::Params::from_json(&std::fs::read_to_string(f).unwrap_or(f.into()))?,
                }
            }
            let (mut pts, k) = (0.0, n.unwrap_or(150));
            for m in ladder::TEAM {
                let (s, st) = versus(&lib, m, &me, &Player::new(arena_ai::Kind::V1), k, 800_000);
                let p = (s.wins as f32 + 0.5 * s.draws as f32) / k as f32;
                pts += p / 4.0;
                print!("{} {:.0} (préc {:.2}/{:.2})  ", m.id(), p * 100.0, accuracy(&st[0]), accuracy(&st[1]));
            }
            println!(" => {:.1} % ± {:.1}", pts * 100.0, 98.0 / (4.0 * k as f32).sqrt());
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
            // aim <parties> [adversaire] [-esquive]
            let mut foe = Player::new(args.get(3).and_then(|k| arena_ai::Kind::parse(k)).unwrap_or(arena_ai::Kind::Ranged));
            foe.on.dodge = args.get(4).is_none();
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
            let path = args.get(3).ok_or("chemin du candidat manquant")?;
            // Enregistré à chaque génération : une interruption ne perd rien.
            let start = match args.get(7) {
                Some(f) => arena_ai::Params::from_json(&std::fs::read_to_string(f)?)?,
                None => arena_ai::Params::trained(),
            };
            tune::train(&lib, &start, n.unwrap_or(40), num(4, 8), num(5, 16), num(6, 1) as u64, |p, log| {
                let _ = std::fs::write(path, serde_json::to_string_pretty(p).unwrap());
                let _ = std::fs::write(format!("{path}.log"), serde_json::to_string(log).unwrap());
            });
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
        _ => eprintln!("usage : arena-eval bench [parties] [rapport.json] | train | promote | ladder | mode | aim | draft"),
    }
    Ok(())
}

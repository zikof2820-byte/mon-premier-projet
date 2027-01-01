//! Apprend le modèle de sélection, puis vérifie qu'il fait vraiment gagner.
use crate::*;
use arena_ai::draft::*;
use serde_json::{json, Value};

struct Game {
    map: String,
    a: Vec<usize>,
    b: Vec<usize>,
    win: f32,
}
const MODES: [ModeKind; 4] = [ModeKind::Gems, ModeKind::Ball, ModeKind::Heist, ModeKind::Knockout];

fn result(lib: &Library, mode: ModeKind, map: usize, a: &[usize], b: &[usize], seed: u64) -> f32 {
    let p = Player::new(Kind::Pro);
    let flip = seed % 2 == 1;
    let picks = if flip { [b, a].concat() } else { [a, b].concat() };
    let m = Match { mode, map: lib.maps_for(mode)[map].clone(), picks, players: vec![p; 6], seed };
    match play(lib, &m, None).outcome.winner {
        None => 0.5,
        Some(w) => ((w == 0) != flip) as u8 as f32,
    }
}

fn fit(games: &[Game], maps: &[String], nf: usize) -> ModeModel {
    let mut m = ModeModel {
        base: maps.iter().map(|k| (k.clone(), vec![0.0; nf])).collect(),
        with: vec![vec![0.0; nf]; nf],
        vs: vec![vec![0.0; nf]; nf],
    };
    // Descente de gradient sur la vraisemblance, avec rappel vers zéro.
    let n = games.len() as f32;
    for it in 0..400 {
        let lr = 2.0 / (1.0 + it as f32 / 100.0);
        let mut g = ModeModel { base: maps.iter().map(|k| (k.clone(), vec![0.0; nf])).collect(), with: vec![vec![0.0; nf]; nf], vs: vec![vec![0.0; nf]; nf] };
        for x in games {
            let e = (x.win - sigmoid(m.logit(&x.map, &x.a, &x.b))) / n;
            for (t, s) in [(&x.a, e), (&x.b, -e)] {
                for i in 0..3 {
                    g.base.get_mut(&x.map).unwrap()[t[i]] += s;
                    for j in 0..i {
                        g.with[t[i]][t[j]] += s;
                        if t[i] != t[j] {
                            g.with[t[j]][t[i]] += s;
                        }
                    }
                }
            }
            for p in &x.a {
                for q in &x.b {
                    if p != q {
                        g.vs[*p][*q] += e;
                        g.vs[*q][*p] -= e;
                    }
                }
            }
        }
        let up = |w: &mut f32, d: f32| *w += lr * (d - 0.004 * *w);
        for (k, v) in &mut m.base {
            v.iter_mut().zip(&g.base[k]).for_each(|(w, d)| up(w, *d));
        }
        for i in 0..nf {
            for j in 0..nf {
                up(&mut m.with[i][j], g.with[i][j]);
                up(&mut m.vs[i][j], g.vs[i][j]);
            }
        }
    }
    m
}

/// `n` parties d'apprentissage par mode ; un cinquième de plus sert au contrôle.
pub fn learn(lib: &Library, n: usize) -> (Model, Value) {
    let nf = lib.fighters.len();
    let mut model = Model::default();
    let mut rep = vec![];
    for (mi, mode) in MODES.into_iter().enumerate() {
        let maps: Vec<String> = lib.maps_for(mode).iter().map(|m| m.id.clone()).collect();
        let games = parallel(n + n / 5, |i| {
            let mut r = Rng(2_000_000_000 + (mi * 10_000_000 + i) as u64);
            let map = r.below(maps.len());
            let mut comp = || (0..3).map(|_| r.below(nf)).collect::<Vec<_>>();
            let (a, b) = (comp(), comp());
            let win = result(lib, mode, map, &a, &b, i as u64 + 77);
            Game { map: maps[map].clone(), a, b, win }
        });
        let m = fit(&games[..n], &maps, nf);
        let hold: Vec<_> = games[n..].iter().filter(|g| g.win != 0.5).collect();
        let good = hold.iter().filter(|g| (m.logit(&g.map, &g.a, &g.b) > 0.0) == (g.win == 1.0)).count();
        let (lo, hi) = wilson(good as f32, hold.len() as f32);
        println!("{} : issue bien prédite {:.3} [{lo:.3} ; {hi:.3}] sur {} parties inédites", mode.id(), good as f32 / hold.len() as f32, hold.len());
        rep.push(json!({"mode": mode.id(), "accuracy": good as f32 / hold.len() as f32, "ic95": [lo, hi], "games": hold.len()}));
        model.modes.insert(mode.id().into(), m);
    }
    (model, json!(rep))
}

/// Dernier choix de l'équipe : le modèle contre un tirage au hasard, mêmes parties. Trois combattants possédés sur six.
pub fn check(lib: &Library, model: &Model, n: usize) -> Value {
    let nf = lib.fighters.len();
    let mut rows = vec![];
    let mut total = [0.0f32; 2];
    for (mi, mode) in MODES.into_iter().enumerate() {
        let maps = lib.maps_for(mode);
        let res = parallel(n, |i| {
            let mut r = Rng(3_000_000_000 + (mi * 10_000_000 + i) as u64);
            let map = r.below(maps.len());
            let mut owned: Vec<usize> = (0..nf).collect();
            r.shuffle(&mut owned);
            owned.truncate(nf / 2);
            let allies = [r.below(nf), r.below(nf)];
            let foes: Vec<usize> = (0..3).map(|_| r.below(nf)).collect();
            let best = model.rank(mode.id(), &maps[map].id, &owned, &allies, &foes)[0].fighter;
            let rand = owned[r.below(owned.len())];
            let go = |f: usize| result(lib, mode, map, &[allies[0], allies[1], f], &foes, i as u64 + 990_000);
            [go(best), go(rand)]
        });
        let mean = |k: usize| res.iter().map(|x| x[k]).sum::<f32>() / n as f32;
        println!("{} : {:.3} de victoires avec le modèle, {:.3} au hasard", mode.id(), mean(0), mean(1));
        total[0] += mean(0) / 4.0;
        total[1] += mean(1) / 4.0;
        rows.push(json!({"mode": mode.id(), "model": mean(0), "random": mean(1)}));
    }
    println!("ensemble : {:.3} contre {:.3}", total[0], total[1]);
    json!({"games_per_mode": n, "rows": rows, "model": total[0], "random": total[1]})
}

use arena_sim::*;

fn lib() -> Library {
    Library::load().unwrap()
}
fn world(mode: ModeKind, picks: &[&str], seed: u64) -> World {
    let l = lib();
    let p: Vec<usize> = picks.iter().map(|s| l.fighter(s).unwrap()).collect();
    World::new(l.fighters.clone(), l.maps_for(mode)[0].clone(), mode, &p, seed).unwrap()
}
const SIX: [&str; 6] = ["solene", "granit", "cobalt", "solene", "granit", "cobalt"];
/// Éloigne tout le monde sauf 0 et 3, placés face à face en terrain libre.
fn duel(picks: [&str; 6], gap: f32) -> World {
    let l = lib();
    let p: Vec<usize> = picks.iter().map(|s| l.fighter(s).unwrap()).collect();
    let mut w = World::new(l.fighters.clone(), l.map("plaine").unwrap(), ModeKind::Knockout, &p, 1).unwrap();
    for i in [1, 2, 4, 5] {
        w.units[i].pos = v2(if i < 3 { 1.5 } else { 19.5 }, i as f32 + 0.5);
    }
    w.units[0].pos = v2(5.5, 14.5);
    w.units[3].pos = v2(5.5 + gap, 14.5);
    w
}

#[test]
fn bad_data_is_refused() {
    let bad = FIGHTERS_JSON.replacen("\"hp\":7200", "\"hp\":-1", 1);
    assert!(data::parse_fighters(&bad).unwrap_err().contains("granit"));
    assert!(data::parse_maps(r##"[{"id":"x","name":"x","sym":"rot","rows":["...","..."]}]"##).unwrap_err().contains("départ"));
    assert!(data::parse_maps(r##"[{"id":"x","name":"x","sym":"rot","rows":["...",".."]}]"##).is_err());
}
#[test]
fn maps_are_fair() {
    for m in lib().maps {
        let (w, h) = (m.w as i32, m.h as i32);
        for y in 0..h {
            for x in 0..w {
                assert_eq!(m.tile(x, y), m.tile(w - 1 - x, h - 1 - y), "{} {x},{y}", m.id);
            }
        }
    }
}
#[test]
fn walls_stop_bodies_and_rays() {
    let m = lib().map("carrefour").unwrap();
    let mut p = v2(10.5, 6.5);
    for _ in 0..600 {
        p = slide(&m, p, v2(-0.09, -0.05));
        assert!(m.fits(p, BODY));
    }
    // Mur en (6,4) et (7,4).
    assert!(!m.los(v2(7.5, 3.5), v2(7.5, 6.5)));
    assert!(m.los(v2(9.5, 3.5), v2(9.5, 6.5)));
}
#[test]
fn shot_hits_and_charges_super() {
    let mut w = duel(SIX, 6.0);
    let hp = w.units[3].hp;
    w.step(&[Action { fire: Some(v2(1.0, 0.0)), ..Default::default() }]);
    for _ in 0..30 {
        w.step(&[]);
    }
    assert_eq!(w.units[3].hp, hp - 1500.0);
    assert!(w.units[0].charge > 0.3);
    assert_eq!((w.units[0].stats.attacks, w.units[0].stats.hits), (1, 1));
}
#[test]
fn shot_can_be_dodged_and_has_range() {
    let mut w = duel(SIX, 8.0);
    let hp = w.units[3].hp;
    w.step(&[Action { fire: Some(v2(1.0, 0.0)), ..Default::default() }]);
    let mut a = [Action::default(); 6];
    a[3].mv = v2(0.0, 1.0);
    for _ in 0..30 {
        w.step(&a);
    }
    assert_eq!(w.units[3].hp, hp);
    let mut w = duel(SIX, 11.0);
    w.step(&[Action { fire: Some(v2(1.0, 0.0)), ..Default::default() }]);
    for _ in 0..60 {
        w.step(&[]);
    }
    assert_eq!(w.units[3].hp, hp);
}
#[test]
fn ammo_runs_out_and_reloads() {
    let mut w = duel(SIX, 11.0);
    let a = [Action { fire: Some(v2(1.0, 0.0)), ..Default::default() }];
    for _ in 0..45 {
        w.step(&a);
    }
    assert_eq!(w.units[0].stats.attacks, 3);
    for _ in 0..60 {
        w.step(&[]);
    }
    assert!(w.units[0].ammo >= 1.0);
}
#[test]
fn every_ability_works() {
    // Super à charge pleine, puis gadget.
    let go = |id: &str| {
        let mut w = duel([id, "granit", "cobalt", "granit", "granit", "cobalt"], 3.0);
        w.units[0].charge = 1.0;
        w.units[0].hp = 1500.0;
        let (h0, h3) = (w.units[0].hp, w.units[3].hp);
        w.step(&[Action { sup: Some(v2(3.0, 0.0)), ..Default::default() }]);
        for _ in 0..40 {
            w.step(&[]);
        }
        assert_eq!(w.units[0].stats.supers, 1);
        assert!(w.units[3].hp < h3 || w.units[0].hp > h0 + 1000.0, "{id}");
        w.step(&[Action { gadget: true, ..Default::default() }]);
        assert_eq!(w.units[0].gadget_uses, 2, "{id}");
        let u = &w.units[0];
        assert!(u.shield.0 > 0.0 || u.haste.0 > 0.0 || u.hp > h0, "{id}");
    };
    for f in ["granit", "vesper", "solene", "kaolin", "tilleul", "cobalt"] {
        go(f);
    }
}
#[test]
fn melee_and_lob() {
    let mut w = duel(["vesper", "granit", "cobalt", "granit", "granit", "cobalt"], 2.0);
    let hp = w.units[3].hp;
    w.step(&[Action { fire: Some(v2(-1.0, 0.0)), ..Default::default() }]);
    assert_eq!(w.units[3].hp, hp, "dans le dos");
    for _ in 0..20 {
        w.step(&[]);
    }
    w.step(&[Action { fire: Some(v2(1.0, 0.0)), ..Default::default() }]);
    assert!(w.units[3].hp < hp);
}
#[test]
fn bush_hides_until_close_or_firing() {
    let mut w = duel(SIX, 6.0);
    w.units[3].pos = v2(1.5, 9.5); // buisson de « plaine »
    w.units[0].pos = v2(6.5, 9.5);
    for i in [1, 2] {
        w.units[i].pos = v2(19.5, 30.5);
    }
    assert_eq!(w.map.at(w.units[3].pos), Tile::Bush);
    assert!(!visible(&w, 0, 3));
    w.units[3].reveal = 0.5;
    assert!(visible(&w, 0, 3));
    w.units[3].reveal = 0.0;
    w.units[0].pos = v2(3.0, 9.5);
    assert!(visible(&w, 0, 3));
}
#[test]
fn gems_drop_on_death_and_win() {
    let mut w = world(ModeKind::Gems, &SIX, 1);
    w.units[0].gems = 10;
    w.step(&[]);
    assert!(matches!(&w.mode, ModeState::Gems(g) if g.countdown.is_some()));
    let mut lost = w.clone();
    lost.hurt(0, 99999.0, Some(3), 7);
    assert_eq!(lost.pickups.iter().filter(|p| p.kind == PickKind::Gem).count(), 11);
    for _ in 0..500 {
        w.step(&[]);
    }
    assert_eq!(w.outcome.unwrap().winner, Some(0));
    for _ in 0..200 {
        lost.step(&[]);
    }
    assert!(lost.outcome.is_none() && lost.units[0].alive, "réapparition");
}
#[test]
fn ball_scores_and_resets() {
    let mut w = world(ModeKind::Ball, &SIX, 1);
    w.units[0].pos = w.map.center();
    w.step(&[]);
    assert_eq!(modes::ball_holder(&w), Some(0));
    w.units[0].pos = v2(10.5, 5.5);
    w.units[3].pos = v2(1.5, 1.5);
    w.units[4].pos = v2(2.5, 1.5);
    w.units[5].pos = v2(3.5, 1.5);
    w.step(&[Action { fire: Some(v2(0.0, -1.0)), ..Default::default() }]);
    for _ in 0..60 {
        w.step(&[]);
    }
    let ModeState::Ball(b) = &w.mode else { panic!() };
    assert_eq!(b.score, [1, 0]);
    assert_eq!(b.pos, w.map.center());
    assert_eq!(w.units[0].stats.goals, 1);
}
#[test]
fn heist_ends_when_safe_breaks() {
    let mut w = world(ModeKind::Heist, &SIX, 1);
    w.safes[1].hp = 1000.0;
    w.units[0].pos = w.safes[1].pos + v2(0.0, 5.0);
    for i in 3..6 {
        w.units[i].pos = v2(1.5, 1.5);
    }
    w.step(&[Action { fire: Some(v2(0.0, -1.0)), ..Default::default() }]);
    for _ in 0..30 {
        w.step(&[]);
    }
    assert_eq!(w.outcome.unwrap().winner, Some(0));
}
#[test]
fn all_modes_terminate_with_random_play_and_replay_identically() {
    for mode in ModeKind::ALL {
        let l = lib();
        for map in l.maps_for(mode) {
            let run = |seed: u64| {
                let n = if mode == ModeKind::Showdown { 10 } else { 6 };
                let picks: Vec<usize> = (0..n).map(|i| (i + seed as usize) % 6).collect();
                let mut w = World::new(l.fighters.clone(), map.clone(), mode, &picks, seed).unwrap();
                let mut r = Rng(seed ^ 99);
                while w.outcome.is_none() {
                    let a: Vec<Action> = (0..n)
                        .map(|_| {
                            let d = v2(r.range(-1.0, 1.0), r.range(-1.0, 1.0));
                            Action { mv: d, fire: (r.f() < 0.1).then_some(d * 6.0), sup: Some(d * 5.0), gadget: r.f() < 0.01 }
                        })
                        .collect();
                    w.step(&a);
                    assert!(w.tick < 30 * 320, "{mode:?} ne finit pas");
                    assert!(w.units.iter().all(|u| u.pos.finite() && w.map.fits(u.pos, BODY)));
                }
                w.digest()
            };
            assert_eq!(run(5), run(5));
            assert_ne!(run(5), run(6));
        }
    }
}
#[test]
fn showdown_ranks_are_a_permutation() {
    let mut w = world(ModeKind::Showdown, &["cobalt"; 10], 3);
    while w.outcome.is_none() {
        w.step(&[]);
    }
    let mut r = w.outcome.unwrap().rank;
    r.sort();
    assert_eq!(r, (1..=10).collect::<Vec<u8>>());
}
#[test]
fn bad_actions_are_harmless() {
    let mut w = duel(SIX, 6.0);
    let n = f32::NAN;
    for _ in 0..30 {
        w.step(&[Action { mv: v2(n, 1.0), fire: Some(v2(n, n)), sup: Some(v2(f32::INFINITY, 0.0)), gadget: false }]);
    }
    assert!(w.units[0].pos.finite());
}

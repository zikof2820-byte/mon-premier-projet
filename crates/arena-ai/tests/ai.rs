use arena_ai::*;
use arena_sim::*;

fn setup(picks: [&str; 6]) -> (World, Know) {
    let l = Library::load().unwrap();
    let p: Vec<usize> = picks.iter().map(|s| l.fighter(s).unwrap()).collect();
    let map = l.map("plaine").unwrap();
    let mut w = World::new(l.fighters.clone(), map.clone(), ModeKind::Knockout, &p, 1).unwrap();
    for i in [1, 2, 4, 5] {
        w.hurt(i, 1e6, None, 0);
    }
    w.units[0].pos = v2(5.5, 14.5);
    w.units[3].pos = v2(13.0, 14.5);
    (w, Know { fighters: l.fighters.clone(), map })
}
const SNIPERS: [&str; 6] = ["solene"; 6];

#[test]
fn dodges_a_long_shot_despite_reaction_time() {
    let survive = |dodge: bool| {
        (0..20).filter(|s| {
            let (mut w, k) = setup(SNIPERS);
            let mut a = make(Kind::Pro, &k, &Params::default(), Toggles { dodge, ..Default::default() }, 6, *s);
            let hp = w.units[0].hp;
            for t in 0..30 {
                let mut acts = [Action::default(); 6];
                acts[0] = Action { mv: a.act(observe(&w, 0)).mv, ..Default::default() };
                if t == 8 {
                    acts[3].fire = Some(w.units[0].pos - w.units[3].pos);
                }
                w.step(&acts);
            }
            w.units[0].hp == hp
        }).count()
    };
    assert!(survive(true) >= 17, "{}", survive(true));
}
#[test]
fn reaction_delay_is_real() {
    let (mut w, k) = setup(SNIPERS);
    w.units[3].pos = v2(5.5, 31.0); // hors de vue
    let mut a = make(Kind::Pro, &k, &Params::default(), Toggles::default(), 6, 1);
    for _ in 0..10 {
        a.act(observe(&w, 0));
        w.tick += 1;
    }
    w.units[3].pos = v2(12.0, 14.5);
    let first = (0..30).find(|_| {
        let f = a.act(observe(&w, 0)).fire.is_some();
        w.tick += 1;
        f
    });
    assert!(first.expect("doit finir par tirer") >= 6);
}
#[test]
fn leads_a_steady_target() {
    let (mut w, k) = setup(SNIPERS);
    w.units[3].pos = v2(11.0, 10.0);
    let mut a = make(Kind::Pro, &k, &Params::default(), Toggles::default(), 6, 1);
    for t in 0..40 {
        let act = a.act(observe(&w, 0));
        if let Some(f) = act.fire.filter(|_| t > 12) {
            // La cible descend : le point visé doit être devant elle.
            assert!(w.units[0].pos.y + f.y > w.units[3].pos.y + 0.3);
            return;
        }
        let mut acts = [Action::default(); 6];
        acts[3].mv = v2(0.0, 1.0);
        w.step(&acts);
    }
    panic!("n'a jamais tiré");
}
#[test]
fn wounded_unit_retreats() {
    let (mut w, k) = setup(["solene", "solene", "solene", "granit", "granit", "granit"]);
    w.units[0].hp = 600.0;
    w.units[3].pos = v2(10.0, 14.5);
    let mut a = make(Kind::Pro, &k, &Params::default(), Toggles::default(), 6, 1);
    let d0 = w.units[0].pos.dist(w.units[3].pos);
    for _ in 0..45 {
        let act = a.act(observe(&w, 0));
        w.step(&[Action { mv: act.mv, ..Default::default() }]);
    }
    assert!(w.units[0].pos.dist(w.units[3].pos) > d0 + 1.0, "{}", a.explain());
}
#[test]
fn params_round_trip() {
    let p = Params::trained();
    assert_eq!(Params::from_vec(&p.to_vec()), p);
    assert_eq!(Params::from_json(&serde_json::to_string(&p).unwrap()).unwrap(), p);
    assert!(Params::from_json(r#"{"inconnu":1}"#).is_err());
}
#[test]
fn draft_only_offers_owned_fighters() {
    let v = vec![vec![0.0; 6]; 6];
    let mut m = draft::Model::default();
    m.modes.insert("gemmes".into(), draft::ModeModel { base: [("plaine".to_string(), vec![5.0, 0.0, 1.0, 2.0, 0.0, 0.0])].into(), with: v.clone(), vs: v });
    let r = m.rank("gemmes", "plaine", &[1, 2, 3], &[0, 0], &[4]);
    assert_eq!(r.iter().map(|p| p.fighter).collect::<Vec<_>>(), [3, 2, 1]);
}
#[test]
fn learns_that_a_target_zigzags() {
    // Même combattant, deux habitudes : tout droit, ou demi-tour toutes les 0,3 s.
    let habit = |turn: u32| {
        let (mut w, k) = setup(SNIPERS);
        w.units[3].pos = v2(11.0, 5.0);
        let mut p = percept::Perception::new(6, true);
        for t in 0..150u32 {
            p.update(observe(&w, 0), &k);
            let mut acts = [Action::default(); 6];
            acts[3].mv = v2(0.0, if (t / turn) % 2 == 0 { 1.0 } else { -1.0 });
            w.step(&acts);
        }
        p.tracks.iter().find(|t| t.id == 3).expect("cible suivie").keep(0.8)
    };
    let (straight, zigzag) = (habit(140), habit(9));
    assert!(straight > zigzag + 0.15, "{straight} {zigzag}");
}
#[test]
fn scores_with_the_ball_when_the_lane_is_open() {
    let l = Library::load().unwrap();
    for map in ["plaine", "carrefour", "dedale"] {
        let m = l.map(map).unwrap();
        let mut w = World::new(l.fighters.clone(), m.clone(), ModeKind::Ball, &[0, 1, 2, 3, 4, 5], 3).unwrap();
        let k = Know { fighters: l.fighters.clone(), map: m.clone() };
        for i in 3..6 {
            w.hurt(i, 1e6, None, 0);
        }
        let mut team: Vec<_> = (0..3).map(|i| make(Kind::Pro, &k, &Params::default(), Toggles::default(), 6, i)).collect();
        let mut goal = false;
        for _ in 0..450 {
            let mut acts = [Action::default(); 6];
            for i in 0..3 {
                acts[i] = team[i].act(observe(&w, i));
            }
            w.step(&acts);
            goal |= w.units.iter().any(|u| u.stats.goals > 0);
        }
        assert!(goal, "aucun but sur {map}");
    }
}

//! Pont navigateur : une seule fonction `call(json) -> json`, plus la gestion de la mémoire.
use arena_ai::*;
use arena_sim::*;
use serde::Deserialize;
use serde_json::{json, Value};
use std::cell::RefCell;

struct Game {
    w: World,
    agents: Vec<Box<dyn Agent>>,
    human: Option<Action>,
}
thread_local! {
    static LIB: Library = Library::load().expect("données embarquées invalides");
    static GAME: RefCell<Option<Game>> = const { RefCell::new(None) };
    static OUT: RefCell<Vec<u8>> = const { RefCell::new(vec![]) };
}

#[derive(Deserialize)]
#[serde(tag = "op", rename_all = "snake_case")]
enum Req {
    Info,
    New {
        mode: String,
        map: String,
        picks: Vec<usize>,
        /// Type d'agent de chaque joueur ; « humain » permis en première place seulement.
        players: Vec<String>,
        delay_ms: f32,
        seed: u32,
    },
    Step { n: u32, #[serde(default)] human: Option<Human> },
    /// Joue la partie en cours jusqu'au bout.
    Finish,
    Draft { mode: String, map: String, owned: Vec<usize>, allies: Vec<usize>, foes: Vec<usize> },
}
#[derive(Deserialize)]
struct Human {
    mv: [f32; 2],
    fire: Option<[f32; 2]>,
    sup: Option<[f32; 2]>,
    gadget: bool,
}

fn vec2(a: [f32; 2]) -> V2 {
    v2(a[0], a[1])
}

fn step(g: &mut Game) {
    let acts: Vec<Action> = (0..g.w.units.len()).map(|i| {
        if !g.w.units[i].alive {
            Action::default()
        } else if let (0, Some(h)) = (i, g.human) {
            h
        } else {
            g.agents[i].act(observe(&g.w, i))
        }
    }).collect();
    g.w.step(&acts);
}

fn state(g: &Game) -> Value {
    let w = &g.w;
    let r = |v: f32| (v * 100.0).round() / 100.0;
    let (mut score, mut count, mut ball) = (json!(null), json!(null), json!(null));
    match &w.mode {
        ModeState::Gems(m) => {
            score = json!([modes::gems::held(w, 0), modes::gems::held(w, 1)]);
            count = json!(m.countdown.map(|(t, s)| (t, s.max(0.0).ceil())));
        }
        ModeState::Ball(b) => {
            score = json!(b.score);
            ball = json!([r(b.pos.x), r(b.pos.y)]);
        }
        ModeState::Knockout(k) => score = json!(k.wins),
        ModeState::Heist => score = json!(w.safes.iter().map(|s| (s.hp / s.max_hp * 100.0).ceil()).collect::<Vec<_>>()),
        ModeState::Showdown => {}
    }
    json!({
        "tick": w.tick, "time": r(w.time()), "zone": r(w.zone), "score": score, "count": count, "ball": ball,
        "units": w.units.iter().enumerate().map(|(i, u)| json!({
            "t": u.team, "f": u.fighter, "x": r(u.pos.x), "y": r(u.pos.y), "hp": u.hp.round(), "max": u.max_hp, "ammo": r(u.ammo),
            "ch": r(u.charge), "alive": u.alive, "cubes": u.cubes, "gems": u.gems, "gad": u.gadget_uses, "sh": u.shield.0 > 0.0, "ha": u.haste.0 > 0.0,
            "bush": w.map.at(u.pos) == Tile::Bush,
            "seen": u.team == w.units[0].team || visible(w, 0, i), "why": if u.alive { g.agents[i].explain() } else { String::new() },
        })).collect::<Vec<_>>(),
        "shots": w.shots.iter().map(|s| json!([r(s.pos.x), r(s.pos.y), s.radius, s.team, s.is_super])).collect::<Vec<_>>(),
        "lobs": w.lobs.iter().map(|l| json!([r(l.from.x), r(l.from.y), r(l.to.x), r(l.to.y), r(1.0 - l.t / l.total), l.radius, l.team])).collect::<Vec<_>>(),
        "crates": w.crates.iter().map(|c| json!([c.pos.x, c.pos.y, c.hp / 4000.0])).collect::<Vec<_>>(),
        "pickups": w.pickups.iter().map(|p| json!([r(p.pos.x), r(p.pos.y), p.kind])).collect::<Vec<_>>(),
        "safes": w.safes.iter().map(|s| json!([s.pos.x, s.pos.y, s.hp / s.max_hp, s.team])).collect::<Vec<_>>(),
        "outcome": w.outcome,
        "stats": w.outcome.as_ref().map(|_| w.units.iter().map(|u| &u.stats).collect::<Vec<_>>()),
    })
}

fn handle(req: Req) -> Result<Value, String> {
    LIB.with(|lib| match req {
        Req::Info => Ok(json!({
            "fighters": &*lib.fighters,
            "maps": lib.maps.iter().map(|m| json!({"id": m.id, "name": m.name, "w": m.w, "h": m.h, "solo": m.solo,
                "tiles": m.tiles.iter().map(|t| match t { Tile::Floor => '.', Tile::Wall => '#', Tile::Bush => 'b', Tile::Water => 'w' }).collect::<String>()})).collect::<Vec<_>>(),
            "modes": ModeKind::ALL.map(|m| m.id()),
            "params": Params::trained(),
        })),
        Req::New { mode, map, picks, players, delay_ms, seed } => {
            let kind = ModeKind::parse(&mode).ok_or("mode inconnu")?;
            let map = lib.map(&map).ok_or("carte inconnue")?;
            if players.len() != picks.len() {
                return Err("un type de joueur est attendu par combattant".into());
            }
            let w = World::new(lib.fighters.clone(), map.clone(), kind, &picks, seed as u64)?;
            let know = Know { fighters: lib.fighters.clone(), map };
            let delay = (delay_ms.clamp(0.0, 1000.0) / 1000.0 / DT).round() as usize;
            let mut agents = vec![];
            for (i, p) in players.iter().enumerate() {
                let human = p == "humain" && i == 0;
                let k = if human { Kind::Walker } else { Kind::parse(p).ok_or("type de joueur inconnu")? };
                agents.push(make(k, &know, &Params::trained(), Toggles::default(), delay, seed as u64 * 31 + i as u64));
            }
            let human = (players[0] == "humain").then(Action::default);
            let g = Game { w, agents, human };
            let s = state(&g);
            GAME.set(Some(g));
            Ok(s)
        }
        Req::Step { n, human } => GAME.with_borrow_mut(|g| {
            let g = g.as_mut().ok_or("aucune partie en cours")?;
            if let (Some(a), Some(h)) = (g.human.as_mut(), human) {
                *a = Action { mv: vec2(h.mv), fire: h.fire.map(vec2), sup: h.sup.map(vec2), gadget: h.gadget };
            }
            for _ in 0..n.min(300) {
                step(g);
            }
            Ok(state(g))
        }),
        Req::Finish => GAME.with_borrow_mut(|g| {
            let g = g.as_mut().ok_or("aucune partie en cours")?;
            while g.w.outcome.is_none() {
                step(g);
            }
            Ok(state(g))
        }),
        Req::Draft { mode, map, owned, allies, foes } => {
            let n = lib.fighters.len();
            if owned.iter().chain(&allies).chain(&foes).any(|f| *f >= n) {
                return Err("combattant inconnu".into());
            }
            Ok(json!(draft::Model::trained().rank(&mode, &map, &owned, &allies, &foes)))
        }
    })
}

/// Traite une requête JSON ; les erreurs reviennent sous la forme `{"error": …}`.
pub fn call_json(s: &str) -> String {
    let r = serde_json::from_str::<Req>(s).map_err(|e| e.to_string()).and_then(handle);
    r.unwrap_or_else(|e| json!({ "error": e })).to_string()
}

#[no_mangle]
pub extern "C" fn alloc(n: usize) -> *mut u8 {
    Box::into_raw(vec![0u8; n].into_boxed_slice()) as *mut u8
}
/// # Safety
/// `p` doit venir de `alloc(n)`, être rempli de `n` octets, et n'est plus utilisable ensuite.
#[no_mangle]
pub unsafe extern "C" fn call(p: *mut u8, n: usize) -> usize {
    let b = Box::from_raw(std::ptr::slice_from_raw_parts_mut(p, n));
    let out = call_json(&String::from_utf8_lossy(&b)).into_bytes();
    let len = out.len();
    OUT.set(out);
    len
}
#[no_mangle]
pub extern "C" fn result_ptr() -> *const u8 {
    OUT.with_borrow(|o| o.as_ptr())
}

#[cfg(test)]
mod tests {
    use super::*;
    fn ask(s: &str) -> Value {
        serde_json::from_str(&call_json(s)).unwrap()
    }
    #[test]
    fn full_game_and_errors() {
        assert_eq!(ask(r#"{"op":"info"}"#)["fighters"].as_array().unwrap().len(), 6);
        assert!(ask("n'importe quoi")["error"].is_string());
        assert!(ask(r#"{"op":"step","n":1}"#)["error"].is_string());
        assert!(ask(r#"{"op":"draft","mode":"gemmes","map":"plaine","owned":[9],"allies":[],"foes":[]}"#)["error"].is_string());
        let s = ask(r#"{"op":"new","mode":"gemmes","map":"plaine","picks":[0,1,2,3,4,5],"players":["humain","arena","arena","fonceur","distance","arena"],"delay_ms":200,"seed":4}"#);
        assert_eq!(s["units"].as_array().unwrap().len(), 6);
        let y = s["units"][0]["y"].as_f64().unwrap();
        let s = ask(r#"{"op":"step","n":15,"human":{"mv":[0,-1],"fire":null,"sup":null,"gadget":false}}"#);
        assert!(s["units"][0]["y"].as_f64().unwrap() < y - 0.5);
        assert!(ask(r#"{"op":"finish"}"#)["outcome"].is_object());
    }
}

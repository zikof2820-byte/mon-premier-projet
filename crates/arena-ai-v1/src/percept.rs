//! Perception retardée, mémoire des adversaires et prédiction.
use crate::Know;
use arena_sim::*;
use std::collections::VecDeque;

/// Ce que l'IA sait ou suppose d'un adversaire.
#[derive(Clone, Debug)]
pub struct Track {
    pub id: usize,
    pub fighter: usize,
    /// Dernière position vue, puis estimée à l'instant présent.
    pub seen: V2,
    pub pos: V2,
    pub vel: V2,
    pub hp: f32,
    pub max_hp: f32,
    pub gems: u32,
    pub cubes: u32,
    pub shielded: bool,
    pub visible: bool,
    pub last: u32,
    /// Munitions estimées en comptant ses tirs.
    pub ammo: f32,
    /// Constance : corrélation (0 à 1) entre sa vitesse et celle d'il y a une demi-seconde.
    pub steady: f32,
    /// Âge de l'information au dernier calcul, en secondes.
    pub lag: f32,
    past: VecDeque<V2>,
    /// Distance moyenne à laquelle il nous tire dessus, rapportée à sa portée.
    pub aggression: f32,
    last_atk: u32,
}

impl Track {
    /// Déplacement moyen attendu au bout de `t` secondes, en secondes de vitesse actuelle.
    /// La direction est supposée se perdre à un rythme exponentiel, appris sur cet adversaire.
    pub fn keep(&self, t: f32) -> f32 {
        let tau = -0.5 / self.steady.clamp(0.05, 0.97).ln();
        tau * (1.0 - (-t / tau).exp())
    }
}

pub struct Perception {
    delay: usize,
    buf: VecDeque<Observation>,
    pub tracks: Vec<Track>,
}

impl Perception {
    pub fn new(delay: usize) -> Self {
        Self { delay, buf: VecDeque::new(), tracks: vec![] }
    }

    /// Rend l'observation vieille de `delay` pas, tirs et alliés ramenés au présent par extrapolation.
    /// L'état de son propre combattant n'est pas retardé.
    pub fn update(&mut self, now: Observation, know: &Know) -> Observation {
        let me = now.me.clone();
        let (tick, time) = (now.tick, now.time);
        self.buf.push_back(now);
        while self.buf.len() > self.delay + 1 {
            self.buf.pop_front();
        }
        let mut o = self.buf[0].clone();
        let lag = (tick - o.tick) as f32 * DT;
        o.me = me;
        self.track(&o, tick, lag, know);
        for s in &mut o.shots {
            s.pos = s.pos + s.vel * lag;
            s.left -= s.vel.len() * lag;
        }
        o.shots.retain(|s| s.left > 0.0);
        for l in &mut o.lobs {
            l.t -= lag;
        }
        o.lobs.retain(|l| l.t > 0.0);
        o.tick = tick;
        o.time = time;
        o
    }

    fn track(&mut self, o: &Observation, now: u32, lag: f32, know: &Know) {
        for t in &mut self.tracks {
            t.visible = false;
            t.ammo = (t.ammo + DT / know.fighters[t.fighter].reload).min(MAX_AMMO);
        }
        for e in &o.enemies {
            let i = match self.tracks.iter().position(|t| t.id == e.id) {
                Some(i) => i,
                None => {
                    self.tracks.push(Track {
                        id: e.id, fighter: e.fighter, seen: e.pos, pos: e.pos, vel: V2::default(), hp: e.hp, max_hp: e.max_hp,
                        gems: 0, cubes: 0, shielded: false, visible: true, last: o.tick, ammo: MAX_AMMO, steady: 0.6, lag: 0.0, past: VecDeque::new(), aggression: 0.8, last_atk: 0,
                    });
                    self.tracks.len() - 1
                }
            };
            let t = &mut self.tracks[i];
            let dt = (o.tick - t.last) as f32 * DT;
            let moved = e.pos - t.seen;
            if dt > 0.0 {
                let raw = moved * (1.0 / dt);
                if dt > 0.5 || raw.len() > know.fighters[e.fighter].speed * 1.8 {
                    t.vel = V2::default(); // réapparition, ruée ou longue absence
                    t.past.clear();
                } else {
                    t.vel = t.vel + (raw - t.vel) * 0.6;
                    t.past.push_back(t.vel);
                    if t.past.len() > 15 {
                        let old = t.past.pop_front().unwrap();
                        let top = old.dot(old).max(t.vel.dot(t.vel));
                        if top > 0.5 {
                            t.steady += ((t.vel.dot(old) / top).clamp(0.0, 1.0) - t.steady) * 0.025;
                        }
                    }
                }
            }
            t.seen = e.pos;
            t.hp = e.hp;
            t.max_hp = e.max_hp;
            t.gems = e.gems;
            t.cubes = e.cubes;
            t.shielded = e.shielded;
            t.visible = true;
            t.last = o.tick;
        }
        let shots = o.shots.iter().map(|s| (s.atk, s.owner, s.is_super)).chain(o.lobs.iter().map(|l| (l.atk, l.owner, l.is_super)));
        for (atk, owner, sup) in shots {
            if let Some(t) = self.tracks.iter_mut().find(|t| t.id == owner && atk > t.last_atk) {
                t.last_atk = atk;
                if !sup {
                    t.ammo = (t.ammo - 1.0).max(0.0);
                }
                let r = know.fighters[t.fighter].attack.range();
                t.aggression += ((t.seen.dist(o.me.pos) / r).min(1.5) - t.aggression) * 0.15;
            }
        }
        // Position présente : on prolonge le mouvement, de moins en moins loin s'il est perdu de vue.
        for t in &mut self.tracks {
            let age = (now - t.last) as f32 * DT;
            t.lag = lag + (age - lag).clamp(0.0, 0.5);
            let ahead = t.vel * t.keep(t.lag);
            t.pos = predict(&know.map, t.seen, ahead);
        }
        // Oubli : 6 s sans le voir, ou case visible et vide.
        self.tracks.retain(|t| {
            let age = (now - t.last) as f32 * DT;
            age < 6.0 && (t.visible || age < 0.4 || o.me.pos.dist(t.pos) > BUSH_SIGHT)
        });
    }
}

/// Avance un point de `d`, arrêté par les obstacles.
pub fn predict(map: &Map, p: V2, d: V2) -> V2 {
    let n = (d.len() / 0.4).ceil().clamp(1.0, 12.0);
    let mut q = p;
    for _ in 0..n as u32 {
        q = slide(map, q, d * (1.0 / n));
    }
    q
}

/// Point à viser pour toucher une cible mobile, et temps de vol.
pub fn intercept(map: &Map, me: V2, e: &Effect, t: &Track, lead: f32) -> (V2, f32) {
    let flight = |d: f32| match *e {
        Effect::Shot { speed, .. } | Effect::Dash { speed, .. } => d / speed,
        Effect::Lob { flight, .. } => flight,
        _ => 0.0,
    };
    let mut time = flight(t.pos.dist(me));
    let mut p = t.pos;
    for _ in 0..3 {
        p = predict(map, t.seen, t.vel * (t.keep(t.lag + time) * lead));
        time = flight(p.dist(me));
    }
    (p, time)
}

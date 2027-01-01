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
    /// Part du mouvement prévu réellement parcourue après 0,4 s et 0,8 s, apprise sur cet adversaire.
    pub gain: [f32; 2],
    /// Écart moyen à la prévision aux mêmes horizons, en part de sa vitesse.
    pub noise: [f32; 2],
    /// Tirs réussis et espérés contre lui : corrige la confiance dans la visée.
    pub landed: f32,
    pub hoped: f32,
    /// Âge de l'information au dernier calcul, en secondes.
    pub lag: f32,
    past: VecDeque<(u32, V2, V2)>,
    /// Distance moyenne à laquelle il nous tire dessus, rapportée à sa portée.
    pub aggression: f32,
    last_atk: u32,
}

impl Track {
    /// Compare la position présente à celle prévue 0,4 s et 0,8 s plus tôt.
    fn learn(&mut self, tick: u32, pos: V2, speed: f32, rate: f32) {
        self.past.push_back((tick, pos, self.vel));
        while self.past.front().is_some_and(|p| tick - p.0 > 24) {
            self.past.pop_front();
        }
        for (k, ago) in [12u32, 24].into_iter().enumerate() {
            let Some((_, p, v)) = self.past.iter().find(|p| tick - p.0 == ago) else { continue };
            let h = ago as f32 * DT;
            let moved = pos - *p;
            if v.len() > speed * 0.4 {
                let g = (moved.dot(*v) / (v.dot(*v) * h)).clamp(-0.5, 1.2);
                self.gain[k] += (g - self.gain[k]) * rate;
            }
            let miss = (moved - *v * (h * self.gain[k])).len() / (speed * h);
            self.noise[k] += (miss.min(1.5) - self.noise[k]) * rate;
        }
    }
    /// Déplacement moyen attendu au bout de `t` secondes, en secondes de vitesse actuelle.
    pub fn keep(&self, t: f32) -> f32 {
        let (a, b) = (0.4 * self.gain[0], 0.8 * self.gain[1]);
        if t < 0.4 {
            t * (1.0 + (self.gain[0] - 1.0) * t / 0.4)
        } else if t < 0.8 {
            a + (b - a) * (t - 0.4) / 0.4
        } else {
            b + (b - a) * 0.5 * ((t - 0.8) / 0.4).min(1.5)
        }
    }
    /// Écart probable à cette prévision, en secondes de vitesse.
    pub fn drift(&self, t: f32) -> f32 {
        let (a, b) = (0.4 * self.noise[0], 0.8 * self.noise[1]);
        if t < 0.4 { a * (t / 0.4).powf(1.5) } else { a + (b - a).max(0.0) * (t - 0.4) / 0.4 }
    }
    /// Correction de la chance de toucher, d'après nos tirs précédents sur lui.
    pub fn trust(&self) -> f32 {
        ((self.landed + 3.0) / (self.hoped + 3.0)).clamp(0.5, 1.4)
    }
}
const PRIOR_GAIN: [f32; 2] = [0.8, 0.6];
const PRIOR_NOISE: [f32; 2] = [0.4, 0.55];

pub struct Perception {
    delay: usize,
    adapt: bool,
    /// Vitesse d'apprentissage des habitudes.
    pub rate: f32,
    buf: VecDeque<Observation>,
    pub tracks: Vec<Track>,
    /// Ce qu'on a appris d'un adversaire, gardé même quand il disparaît.
    memory: Vec<Track>,
    /// Nos tirs en attente de résultat : cible, instant d'arrivée, chance estimée.
    pending: VecDeque<(usize, u32, f32)>,
    charge: f32,
}

impl Perception {
    pub fn new(delay: usize, adapt: bool) -> Self {
        Self { delay, adapt, rate: 0.02, buf: VecDeque::new(), tracks: vec![], memory: vec![], pending: VecDeque::new(), charge: 0.0 }
    }

    /// Note un tir contre `target`, qui doit arriver dans `time` secondes.
    pub fn fired(&mut self, target: usize, tick: u32, time: f32, hope: f32) {
        self.pending.push_back((target, tick + (time / DT) as u32, hope));
    }

    /// La jauge de Super monte quand un tir touche : seul indice dont dispose un joueur.
    fn results(&mut self, tick: u32, charge: f32) {
        let hit = charge > self.charge + 1e-4;
        let full = self.charge >= 1.0;
        self.charge = charge;
        if hit {
            if let Some(i) = self.pending.iter().position(|p| tick.abs_diff(p.1) <= 7) {
                let (id, _, hope) = self.pending.remove(i).unwrap();
                self.note(id, hope, 1.0);
            }
        }
        while self.pending.front().is_some_and(|p| tick > p.1 + 7) {
            let (id, _, hope) = self.pending.pop_front().unwrap();
            if !full {
                self.note(id, hope, 0.0);
            }
        }
    }
    fn note(&mut self, id: usize, hope: f32, hit: f32) {
        if let Some(t) = self.tracks.iter_mut().chain(&mut self.memory).find(|t| t.id == id) {
            // Oubli lent, pour suivre un adversaire qui change de style.
            t.landed = t.landed * 0.93 + hit;
            t.hoped = t.hoped * 0.93 + hope;
        }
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
        if self.adapt {
            self.results(tick, o.me.charge);
        }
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
                    let old = self.memory.iter().position(|t| t.id == e.id).map(|i| self.memory.swap_remove(i));
                    let mut fresh = Track {
                        id: e.id, fighter: e.fighter, seen: e.pos, pos: e.pos, vel: V2::default(), hp: e.hp, max_hp: e.max_hp,
                        gems: 0, cubes: 0, shielded: false, visible: true, last: o.tick, ammo: MAX_AMMO, gain: PRIOR_GAIN, noise: PRIOR_NOISE, landed: 0.0, hoped: 0.0, lag: 0.0, past: VecDeque::new(), aggression: 0.8, last_atk: 0,
                    };
                    if let Some(m) = old {
                        (fresh.gain, fresh.noise, fresh.landed, fresh.hoped) = (m.gain, m.noise, m.landed, m.hoped);
                        (fresh.aggression, fresh.last_atk) = (m.aggression, m.last_atk);
                    }
                    self.tracks.push(fresh);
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
                    if self.adapt {
                        t.learn(o.tick, e.pos, know.fighters[e.fighter].speed, self.rate);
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
        let me = o.me.pos;
        for i in (0..self.tracks.len()).rev() {
            let t = &self.tracks[i];
            let age = (now - t.last) as f32 * DT;
            if !(age < 6.0 && (t.visible || age < 0.4 || me.dist(t.pos) > BUSH_SIGHT)) {
                let t = self.tracks.swap_remove(i);
                self.memory.push(t);
            }
        }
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

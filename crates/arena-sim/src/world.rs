//! État du monde et boucle de simulation à pas fixe.
use crate::data::*;
use crate::geom::*;
use crate::modes::{self, ModeKind, ModeState};
use serde::Serialize;
use std::collections::HashSet;
use std::sync::Arc;

pub const DT: f32 = 1.0 / 30.0;
pub const UNIT_R: f32 = 0.4;
/// Demi-largeur utilisée contre les murs, un peu plus fine pour passer les couloirs d'une case.
pub const BODY: f32 = 0.35;
pub const MAX_AMMO: f32 = 3.0;
pub const REGEN_DELAY: f32 = 3.0;
pub const REGEN_RATE: f32 = 0.13;
pub const CUBE_HP: f32 = 400.0;
pub const CUBE_DMG: f32 = 0.1;
pub const RESPAWN: f32 = 5.0;

#[derive(Clone, Copy, Default, Debug, PartialEq)]
pub struct Action {
    /// Direction de marche ; longueur 1 au plus.
    pub mv: V2,
    /// Visée relative au combattant. Tir droit : direction. Tir en cloche : point d'impact.
    pub fire: Option<V2>,
    pub sup: Option<V2>,
    pub gadget: bool,
}

#[derive(Clone, Debug, Default, Serialize)]
pub struct Stats {
    pub attacks: u32,
    pub hits: u32,
    pub damage: f32,
    pub taken: f32,
    pub healed: f32,
    pub kills: u32,
    pub deaths: u32,
    pub supers: u32,
    pub gadgets: u32,
    pub cubes: u32,
    pub gems: u32,
    pub goals: u32,
    pub safe_damage: f32,
}

#[derive(Clone, Debug)]
pub struct Dash {
    pub vel: V2,
    pub left: f32,
    pub damage: f32,
    pub radius: f32,
    pub hit: u32,
    pub atk: u32,
}

#[derive(Clone, Debug)]
pub struct Unit {
    pub team: u8,
    pub fighter: usize,
    pub pos: V2,
    pub hp: f32,
    pub max_hp: f32,
    pub ammo: f32,
    pub cd: f32,
    /// 0 à 1.
    pub charge: f32,
    pub gadget_uses: u32,
    pub gadget_cd: f32,
    pub alive: bool,
    pub respawn: f32,
    pub since_combat: f32,
    pub reveal: f32,
    pub shield: (f32, f32),
    pub haste: (f32, f32),
    pub dash: Option<Dash>,
    pub cubes: u32,
    pub gems: u32,
    pub spawn: V2,
    pub stats: Stats,
}

#[derive(Clone, Debug)]
pub struct Shot {
    pub id: u32,
    pub atk: u32,
    pub owner: usize,
    pub team: u8,
    pub pos: V2,
    pub vel: V2,
    pub left: f32,
    pub radius: f32,
    pub damage: f32,
    pub pierce: bool,
    pub hit: u32,
    pub is_super: bool,
}
#[derive(Clone, Debug)]
pub struct Lob {
    pub id: u32,
    pub atk: u32,
    pub owner: usize,
    pub team: u8,
    pub from: V2,
    pub to: V2,
    pub t: f32,
    pub total: f32,
    pub radius: f32,
    pub damage: f32,
    pub is_super: bool,
}
#[derive(Clone, Debug)]
pub struct Crate {
    pub pos: V2,
    pub hp: f32,
}
#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
pub enum PickKind {
    Cube,
    Gem,
}
#[derive(Clone, Debug)]
pub struct Pickup {
    pub pos: V2,
    pub kind: PickKind,
}
#[derive(Clone, Debug)]
pub struct Safe {
    pub team: u8,
    pub pos: V2,
    pub hp: f32,
    pub max_hp: f32,
}
pub const SAFE_R: f32 = 0.9;

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Outcome {
    /// `None` : égalité, ou mode solo.
    pub winner: Option<u8>,
    /// Classement de chaque combattant, 1 = premier.
    pub rank: Vec<u8>,
}

#[derive(Clone)]
pub struct World {
    pub fighters: Arc<Vec<Fighter>>,
    pub map: Arc<Map>,
    pub units: Vec<Unit>,
    pub shots: Vec<Shot>,
    pub lobs: Vec<Lob>,
    pub crates: Vec<Crate>,
    pub pickups: Vec<Pickup>,
    pub safes: Vec<Safe>,
    pub mode: ModeState,
    pub tick: u32,
    pub rng: Rng,
    pub outcome: Option<Outcome>,
    /// Ordre des éliminations définitives.
    pub fallen: Vec<usize>,
    /// Demi-côté de la zone sûre, centrée sur la carte.
    pub zone: f32,
    next_id: u32,
    landed: HashSet<u32>,
}

impl World {
    /// `picks` : combattant de chaque joueur. En équipe, les 3 premiers sont l'équipe 0.
    pub fn new(fighters: Arc<Vec<Fighter>>, map: Arc<Map>, kind: ModeKind, picks: &[usize], seed: u64) -> Result<World, String> {
        let solo = kind == ModeKind::Showdown;
        if map.solo != solo {
            return Err(format!("la carte « {} » ne convient pas à ce mode", map.id));
        }
        let n = if solo { 10 } else { 6 };
        if picks.len() != n {
            return Err(format!("il faut {n} combattants, reçu {}", picks.len()));
        }
        if picks.iter().any(|p| *p >= fighters.len()) {
            return Err("combattant inconnu".into());
        }
        let mut rng = Rng(seed);
        let mut order: Vec<usize> = (0..map.spawns[0].len()).collect();
        if solo {
            rng.shuffle(&mut order);
        }
        let units = picks
            .iter()
            .enumerate()
            .map(|(i, f)| {
                let team = if solo { i } else { i / 3 } as u8;
                let pos = if solo { map.spawns[0][order[i]] } else { map.spawns[i / 3][i % 3] };
                let d = &fighters[*f];
                Unit {
                    team, fighter: *f, pos, hp: d.hp, max_hp: d.hp, ammo: MAX_AMMO, cd: 0.0, charge: 0.0,
                    gadget_uses: d.gadget_uses, gadget_cd: 0.0, alive: true, respawn: 0.0, since_combat: 9.0,
                    reveal: 0.0, shield: (0.0, 0.0), haste: (0.0, 1.0), dash: None, cubes: 0, gems: 0, spawn: pos,
                    stats: Stats::default(),
                }
            })
            .collect();
        let mut w = World {
            zone: map.w.max(map.h) as f32,
            fighters, map, units, shots: vec![], lobs: vec![], crates: vec![], pickups: vec![], safes: vec![],
            mode: ModeState::new(kind), tick: 0, rng, outcome: None, fallen: vec![], next_id: 1, landed: HashSet::new(),
        };
        modes::init(&mut w);
        Ok(w)
    }

    pub fn time(&self) -> f32 {
        self.tick as f32 * DT
    }
    pub fn stat(&self, u: usize) -> &Fighter {
        &self.fighters[self.units[u].fighter]
    }
    fn id(&mut self) -> u32 {
        self.next_id += 1;
        self.next_id
    }

    pub fn step(&mut self, actions: &[Action]) {
        if self.outcome.is_some() {
            return;
        }
        for i in 0..self.units.len() {
            let a = actions.get(i).copied().unwrap_or_default();
            self.timers(i);
            if self.units[i].alive {
                self.act(i, a);
            }
        }
        self.move_shots();
        self.land_lobs();
        modes::update(self);
        self.tick += 1;
    }

    fn timers(&mut self, i: usize) {
        let reload = self.stat(i).reload;
        let u = &mut self.units[i];
        if !u.alive {
            return;
        }
        u.cd = (u.cd - DT).max(0.0);
        u.gadget_cd = (u.gadget_cd - DT).max(0.0);
        u.reveal = (u.reveal - DT).max(0.0);
        u.shield.0 = (u.shield.0 - DT).max(0.0);
        u.haste.0 = (u.haste.0 - DT).max(0.0);
        u.ammo = (u.ammo + DT / reload).min(MAX_AMMO);
        u.since_combat += DT;
        if u.since_combat > REGEN_DELAY {
            u.hp = (u.hp + u.max_hp * REGEN_RATE * DT).min(u.max_hp);
        }
    }

    fn act(&mut self, i: usize, a: Action) {
        if self.units[i].dash.is_some() {
            self.run_dash(i);
            return;
        }
        let speed = self.stat(i).speed;
        let u = &self.units[i];
        let haste = if u.haste.0 > 0.0 { u.haste.1 } else { 1.0 };
        let mv = if a.mv.finite() { a.mv.clamp_len(1.0) } else { V2::default() };
        self.units[i].pos = slide(&self.map, u.pos, mv * (speed * haste * DT));

        if a.gadget && self.units[i].gadget_uses > 0 && self.units[i].gadget_cd <= 0.0 {
            let e = self.stat(i).gadget.clone();
            self.units[i].gadget_uses -= 1;
            self.units[i].gadget_cd = 5.0;
            self.units[i].stats.gadgets += 1;
            self.cast(i, &e, v2(1.0, 0.0), true, false);
        }
        let holding = modes::ball_holder(self) == Some(i);
        if let Some(aim) = a.sup.filter(|v| v.finite()) {
            if self.units[i].charge >= 1.0 && !holding {
                let e = self.stat(i).sup.clone();
                self.units[i].charge = 0.0;
                self.units[i].stats.supers += 1;
                self.cast(i, &e, aim, true, true);
                return;
            }
        }
        if let Some(aim) = a.fire.filter(|v| v.finite() && v.len() > 1e-3) {
            let u = &self.units[i];
            if u.ammo >= 1.0 && u.cd <= 0.0 {
                self.units[i].ammo -= 1.0;
                self.units[i].cd = self.stat(i).cooldown;
                if holding {
                    modes::ball::kick(self, i, aim);
                } else {
                    let e = self.stat(i).attack.clone();
                    self.cast(i, &e, aim, false, true);
                }
            }
        }
    }

    /// Exécute un effet. `offensive` : compte dans la précision et révèle le combattant.
    fn cast(&mut self, i: usize, e: &Effect, aim: V2, is_super: bool, offensive: bool) {
        let (pos, team) = (self.units[i].pos, self.units[i].team);
        let boost = 1.0 + CUBE_DMG * self.units[i].cubes as f32;
        let atk = self.id();
        if offensive {
            self.units[i].since_combat = 0.0;
            self.units[i].reveal = 0.6;
            if e.range() > 0.0 {
                self.units[i].stats.attacks += 1;
            }
        }
        let dir = aim.norm();
        match *e {
            Effect::Shot { damage, range, speed, radius, count, spread_deg, pierce } => {
                for k in 0..count {
                    let off = if count > 1 { k as f32 / (count - 1) as f32 - 0.5 } else { 0.0 };
                    let vel = dir.rot(off * spread_deg.to_radians()) * speed;
                    let id = self.id();
                    self.shots.push(Shot { id, atk, owner: i, team, pos, vel, left: range, radius, damage: damage * boost, pierce, hit: 0, is_super });
                }
            }
            Effect::Lob { damage, range, flight, radius } => {
                let id = self.id();
                self.lobs.push(Lob { id, atk, owner: i, team, from: pos, to: pos + aim.clamp_len(range), t: flight, total: flight, radius, damage: damage * boost, is_super });
            }
            Effect::Melee { damage, range, arc_deg } => {
                let cos = (arc_deg.to_radians() / 2.0).cos();
                for t in 0..self.units.len() {
                    let u = &self.units[t];
                    let d = u.pos - pos;
                    if u.alive && u.team != team && d.len() <= range + UNIT_R && (d.len() < 0.6 || d.norm().dot(dir) >= cos) && self.map.los(pos, u.pos) {
                        self.hurt(t, damage * boost, Some(i), atk);
                    }
                }
                let inside = |p: V2, r: f32| (p - pos).len() <= range + r && (p - pos).norm().dot(dir) >= cos;
                for c in (0..self.crates.len()).rev() {
                    if inside(self.crates[c].pos, 0.5) {
                        self.hurt_crate(c, damage * boost, i, atk);
                    }
                }
                for s in 0..self.safes.len() {
                    if self.safes[s].team != team && inside(self.safes[s].pos, SAFE_R) {
                        self.hurt_safe(s, damage * boost, i, atk);
                    }
                }
            }
            Effect::Dash { damage, range, speed, radius } => {
                self.units[i].dash = Some(Dash { vel: dir * speed, left: aim.len().clamp(2.0, range), damage: damage * boost, radius, hit: 0, atk });
            }
            Effect::HealArea { amount, radius } => {
                for t in 0..self.units.len() {
                    if self.units[t].alive && self.units[t].team == team && self.units[t].pos.dist(pos) <= radius {
                        self.heal(t, amount, i);
                    }
                }
            }
            Effect::HealSelf { amount } => self.heal(i, amount, i),
            Effect::Shield { factor, duration } => self.units[i].shield = (duration, factor),
            Effect::Haste { factor, duration } => self.units[i].haste = (duration, factor),
        }
    }

    fn heal(&mut self, t: usize, amount: f32, by: usize) {
        let u = &mut self.units[t];
        let real = amount.min(u.max_hp - u.hp);
        u.hp += real;
        self.units[by].stats.healed += real;
    }

    fn run_dash(&mut self, i: usize) {
        let mut d = self.units[i].dash.take().unwrap();
        let team = self.units[i].team;
        // Deux demi-pas : pas plus d'un tiers de case à la fois.
        for _ in 0..2 {
            let p = self.units[i].pos + d.vel * (DT / 2.0);
            if d.left <= 0.0 || !self.map.fits(p, BODY) {
                return;
            }
            self.units[i].pos = p;
            d.left -= d.vel.len() * DT / 2.0;
            for t in 0..self.units.len() {
                let u = &self.units[t];
                if u.alive && u.team != team && d.hit & (1 << t) == 0 && u.pos.dist(p) < d.radius + UNIT_R {
                    d.hit |= 1 << t;
                    self.hurt(t, d.damage, Some(i), d.atk);
                }
            }
        }
        self.units[i].dash = Some(d);
    }

    fn move_shots(&mut self) {
        let mut shots = std::mem::take(&mut self.shots);
        shots.retain_mut(|s| {
            // Pas d'un quart de case environ, pour ne jamais traverser une cible.
            let n = (s.vel.len() * DT / 0.25).ceil().max(1.0);
            for _ in 0..n as u32 {
                s.pos = s.pos + s.vel * (DT / n);
                s.left -= s.vel.len() * DT / n;
                if s.left <= 0.0 || self.map.at(s.pos) == Tile::Wall {
                    return false;
                }
                for t in 0..self.units.len() {
                    let u = &self.units[t];
                    if u.alive && u.team != s.team && s.hit & (1 << t) == 0 && u.pos.dist(s.pos) < s.radius + UNIT_R {
                        s.hit |= 1 << t;
                        self.hurt(t, s.damage, Some(s.owner), s.atk);
                        if !s.pierce {
                            return false;
                        }
                    }
                }
                if let Some(c) = self.crates.iter().position(|c| c.pos.dist(s.pos) < s.radius + 0.5) {
                    self.hurt_crate(c, s.damage, s.owner, s.atk);
                    return false;
                }
                if let Some(k) = self.safes.iter().position(|k| k.team != s.team && k.pos.dist(s.pos) < s.radius + SAFE_R) {
                    self.hurt_safe(k, s.damage, s.owner, s.atk);
                    return false;
                }
            }
            true
        });
        self.shots = shots;
    }

    fn land_lobs(&mut self) {
        let mut lobs = std::mem::take(&mut self.lobs);
        lobs.retain_mut(|l| {
            l.t -= DT;
            if l.t > 0.0 {
                return true;
            }
            for t in 0..self.units.len() {
                let u = &self.units[t];
                if u.alive && u.team != l.team && u.pos.dist(l.to) < l.radius + UNIT_R * 0.5 {
                    self.hurt(t, l.damage, Some(l.owner), l.atk);
                }
            }
            for c in (0..self.crates.len()).rev() {
                if self.crates[c].pos.dist(l.to) < l.radius + 0.3 {
                    self.hurt_crate(c, l.damage, l.owner, l.atk);
                }
            }
            for k in 0..self.safes.len() {
                if self.safes[k].team != l.team && self.safes[k].pos.dist(l.to) < l.radius + SAFE_R * 0.7 {
                    self.hurt_safe(k, l.damage, l.owner, l.atk);
                }
            }
            false
        });
        self.lobs = lobs;
    }

    fn credit(&mut self, by: usize, amount: f32, atk: u32) {
        if self.landed.insert(atk) {
            self.units[by].stats.hits += 1;
        }
        let need = self.stat(by).super_need;
        self.units[by].charge = (self.units[by].charge + amount / need).min(1.0);
    }

    /// Dégâts à un combattant. `by = None` : zone.
    pub fn hurt(&mut self, t: usize, dmg: f32, by: Option<usize>, atk: u32) {
        let u = &mut self.units[t];
        if !u.alive {
            return;
        }
        let cut = if u.shield.0 > 0.0 { 1.0 - u.shield.1 } else { 1.0 };
        let real = (dmg * cut).min(u.hp);
        u.hp -= real;
        u.since_combat = 0.0;
        u.reveal = u.reveal.max(0.4);
        u.stats.taken += real;
        let dead = u.hp <= 0.0;
        if let Some(b) = by {
            self.units[b].stats.damage += real;
            self.credit(b, real, atk);
        }
        if dead {
            self.units[t].alive = false;
            self.units[t].dash = None;
            self.units[t].respawn = RESPAWN;
            self.units[t].stats.deaths += 1;
            if let Some(b) = by {
                self.units[b].stats.kills += 1;
            }
            modes::on_death(self, t);
        }
    }
    fn hurt_crate(&mut self, c: usize, dmg: f32, by: usize, atk: u32) {
        self.credit(by, dmg.min(self.crates[c].hp), atk);
        self.crates[c].hp -= dmg;
        if self.crates[c].hp <= 0.0 {
            let p = self.crates.remove(c).pos;
            self.pickups.push(Pickup { pos: p, kind: PickKind::Cube });
        }
    }
    fn hurt_safe(&mut self, k: usize, dmg: f32, by: usize, atk: u32) {
        let real = dmg.min(self.safes[k].hp);
        self.safes[k].hp -= real;
        self.units[by].stats.safe_damage += real;
        self.credit(by, real, atk);
    }

    /// Remet un combattant à son point de départ, en pleine forme.
    pub fn revive(&mut self, i: usize) {
        let u = &mut self.units[i];
        u.alive = true;
        u.pos = u.spawn;
        u.hp = u.max_hp;
        u.ammo = MAX_AMMO;
        u.cd = 0.0;
        u.dash = None;
        u.shield = (0.0, 0.0);
        u.haste = (0.0, 1.0);
        u.since_combat = 9.0;
        u.reveal = 0.0;
    }

    /// Répand des objets autour d'un point, sur des cases libres.
    pub fn scatter(&mut self, at: V2, kind: PickKind, n: u32) {
        for _ in 0..n {
            let mut p = at;
            for _ in 0..8 {
                let a = self.rng.range(0.0, std::f32::consts::TAU);
                let q = at + v2(1.0, 0.0).rot(a) * self.rng.range(0.4, 1.3);
                if self.map.fits(q, BODY) && self.map.los(at, q) {
                    p = q;
                    break;
                }
            }
            self.pickups.push(Pickup { pos: p, kind });
        }
    }

    /// Empreinte de l'état, pour vérifier la reproductibilité.
    pub fn digest(&self) -> u64 {
        let mut h = 0xcbf29ce484222325u64;
        let mut add = |v: f32| {
            h = (h ^ v.to_bits() as u64).wrapping_mul(0x100000001b3);
        };
        for u in &self.units {
            for v in [u.pos.x, u.pos.y, u.hp, u.ammo, u.charge, u.gems as f32, u.cubes as f32] {
                add(v);
            }
        }
        for s in &self.shots {
            add(s.pos.x);
            add(s.pos.y);
        }
        add(self.tick as f32);
        h ^ self.rng.0
    }
}

/// Déplacement avec glissement le long des obstacles.
pub fn slide(map: &Map, p: V2, d: V2) -> V2 {
    let mut q = p;
    if map.fits(v2(q.x + d.x, q.y), BODY) {
        q.x += d.x;
    }
    if map.fits(v2(q.x, q.y + d.y), BODY) {
        q.y += d.y;
    }
    q
}

//! Ce qu'un joueur voit réellement. L'IA ne reçoit rien d'autre.
use crate::data::Tile;
use crate::geom::V2;
use crate::modes::{ModeKind, ModeState};
use crate::world::*;

/// Rayon de vue, proche d'un écran de téléphone.
pub const VIEW: f32 = 13.0;
/// Distance à laquelle on découvre un ennemi caché dans un buisson.
pub const BUSH_SIGHT: f32 = 2.2;

#[derive(Clone, Debug)]
pub struct MeObs {
    pub id: usize,
    pub team: u8,
    pub fighter: usize,
    pub pos: V2,
    pub hp: f32,
    pub max_hp: f32,
    pub ammo: f32,
    pub ready: bool,
    pub charge: f32,
    pub gadget_uses: u32,
    pub gadget_ready: bool,
    pub cubes: u32,
    pub gems: u32,
    pub busy: bool,
    pub haste: f32,
}
#[derive(Clone, Debug)]
pub struct UnitObs {
    pub id: usize,
    pub fighter: usize,
    pub pos: V2,
    pub hp: f32,
    pub max_hp: f32,
    pub cubes: u32,
    pub gems: u32,
    pub shielded: bool,
}
#[derive(Clone, Debug)]
pub struct ShotObs {
    pub atk: u32,
    pub owner: usize,
    pub pos: V2,
    pub vel: V2,
    pub left: f32,
    pub radius: f32,
    pub damage: f32,
    pub is_super: bool,
}
#[derive(Clone, Debug)]
pub struct LobObs {
    pub atk: u32,
    pub owner: usize,
    pub to: V2,
    pub t: f32,
    pub radius: f32,
    pub damage: f32,
    pub is_super: bool,
}
#[derive(Clone, Debug)]
pub struct SafeObs {
    pub mine: bool,
    pub pos: V2,
    pub frac: f32,
}
#[derive(Clone, Debug)]
pub struct BallObs {
    pub pos: V2,
    pub vel: V2,
    pub holder: Option<usize>,
}
#[derive(Clone, Debug)]
pub struct Observation {
    pub tick: u32,
    pub mode: ModeKind,
    pub me: MeObs,
    pub allies: Vec<UnitObs>,
    pub enemies: Vec<UnitObs>,
    /// Tirs ennemis visibles.
    pub shots: Vec<ShotObs>,
    pub lobs: Vec<LobObs>,
    pub crates: Vec<V2>,
    pub pickups: Vec<V2>,
    pub safes: Vec<SafeObs>,
    pub ball: Option<BallObs>,
    /// Gemmes ou buts : `[mon équipe, adversaires]`.
    pub score: [u32; 2],
    /// Compte à rebours des gemmes : `(pour mon équipe, secondes)`.
    pub countdown: Option<(bool, f32)>,
    pub zone: f32,
    pub alive: usize,
    pub time: f32,
}

pub fn visible(w: &World, viewer: usize, t: usize) -> bool {
    let (v, u) = (&w.units[viewer], &w.units[t]);
    if !u.alive || u.pos.dist(v.pos) > VIEW {
        return false;
    }
    w.map.at(u.pos) != Tile::Bush
        || u.reveal > 0.0
        || w.units.iter().any(|a| a.team == v.team && a.alive && a.pos.dist(u.pos) < BUSH_SIGHT)
}

pub fn observe(w: &World, i: usize) -> Observation {
    let u = &w.units[i];
    let unit = |k: usize| {
        let o = &w.units[k];
        UnitObs { id: k, fighter: o.fighter, pos: o.pos, hp: o.hp, max_hp: o.max_hp, cubes: o.cubes, gems: o.gems, shielded: o.shield.0 > 0.0 }
    };
    let near = |p: V2| p.dist(u.pos) < VIEW;
    let team = u.team as usize;
    let (mut score, mut countdown, mut ball) = ([0, 0], None, None);
    match &w.mode {
        ModeState::Gems(g) => {
            score = [crate::modes::gems::held(w, u.team), crate::modes::gems::held(w, 1 - u.team)];
            countdown = g.countdown.map(|(t, s)| (t == u.team, s));
        }
        ModeState::Ball(b) => {
            score = [b.score[team], b.score[1 - team]];
            ball = Some(BallObs { pos: b.pos, vel: b.vel, holder: b.holder });
        }
        ModeState::Knockout(k) => score = [k.wins[team], k.wins[1 - team]],
        _ => {}
    }
    Observation {
        tick: w.tick,
        mode: w.mode.kind(),
        me: MeObs {
            id: i, team: u.team, fighter: u.fighter, pos: u.pos, hp: u.hp, max_hp: u.max_hp, ammo: u.ammo, ready: u.cd <= 0.0,
            charge: u.charge, gadget_uses: u.gadget_uses, gadget_ready: u.gadget_cd <= 0.0, cubes: u.cubes, gems: u.gems,
            busy: u.dash.is_some(), haste: if u.haste.0 > 0.0 { u.haste.1 } else { 1.0 },
        },
        allies: (0..w.units.len()).filter(|k| *k != i && w.units[*k].team == u.team && w.units[*k].alive).map(unit).collect(),
        enemies: (0..w.units.len()).filter(|k| w.units[*k].team != u.team && visible(w, i, *k)).map(unit).collect(),
        shots: w.shots.iter().filter(|s| s.team != u.team && near(s.pos))
            .map(|s| ShotObs { atk: s.atk, owner: s.owner, pos: s.pos, vel: s.vel, left: s.left, radius: s.radius, damage: s.damage, is_super: s.is_super }).collect(),
        lobs: w.lobs.iter().filter(|s| s.team != u.team && near(s.to))
            .map(|s| LobObs { atk: s.atk, owner: s.owner, to: s.to, t: s.t, radius: s.radius, damage: s.damage, is_super: s.is_super }).collect(),
        crates: w.crates.iter().map(|c| c.pos).filter(|p| near(*p)).collect(),
        pickups: w.pickups.iter().map(|c| c.pos).filter(|p| near(*p)).collect(),
        safes: w.safes.iter().map(|s| SafeObs { mine: s.team == u.team, pos: s.pos, frac: s.hp / s.max_hp }).collect(),
        ball,
        score,
        countdown,
        zone: w.zone,
        alive: w.units.iter().filter(|u| u.alive).count(),
        time: w.time(),
    }
}

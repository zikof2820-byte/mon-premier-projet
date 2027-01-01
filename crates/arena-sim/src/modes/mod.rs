//! Chaque mode est un module : ses objets, son score, sa fin. Le combat est commun.
pub mod ball;
pub mod gems;
pub mod heist;
pub mod knockout;
pub mod showdown;

use crate::world::*;
use serde::Serialize;

#[derive(Clone, Copy, PartialEq, Eq, Debug, Serialize, Hash)]
pub enum ModeKind {
    Showdown,
    Gems,
    Ball,
    Heist,
    Knockout,
}
impl ModeKind {
    pub const ALL: [ModeKind; 5] = [ModeKind::Showdown, ModeKind::Gems, ModeKind::Ball, ModeKind::Heist, ModeKind::Knockout];
    pub fn id(self) -> &'static str {
        match self {
            ModeKind::Showdown => "survie",
            ModeKind::Gems => "gemmes",
            ModeKind::Ball => "ballon",
            ModeKind::Heist => "coffre",
            ModeKind::Knockout => "elimination",
        }
    }
    pub fn parse(s: &str) -> Option<Self> {
        Self::ALL.into_iter().find(|m| m.id() == s)
    }
}

#[derive(Clone, Debug)]
pub enum ModeState {
    Showdown,
    Gems(gems::Gems),
    Ball(ball::Ball),
    Heist,
    Knockout(knockout::Knockout),
}
impl ModeState {
    pub fn new(k: ModeKind) -> Self {
        match k {
            ModeKind::Showdown => ModeState::Showdown,
            ModeKind::Gems => ModeState::Gems(Default::default()),
            ModeKind::Ball => ModeState::Ball(Default::default()),
            ModeKind::Heist => ModeState::Heist,
            ModeKind::Knockout => ModeState::Knockout(Default::default()),
        }
    }
    pub fn kind(&self) -> ModeKind {
        match self {
            ModeState::Showdown => ModeKind::Showdown,
            ModeState::Gems(_) => ModeKind::Gems,
            ModeState::Ball(_) => ModeKind::Ball,
            ModeState::Heist => ModeKind::Heist,
            ModeState::Knockout(_) => ModeKind::Knockout,
        }
    }
}

pub fn init(w: &mut World) {
    match w.mode.kind() {
        ModeKind::Showdown => showdown::init(w),
        ModeKind::Ball => ball::reset(w),
        ModeKind::Heist => heist::init(w),
        _ => {}
    }
}
pub fn update(w: &mut World) {
    match w.mode.kind() {
        ModeKind::Showdown => showdown::update(w),
        ModeKind::Gems => gems::update(w),
        ModeKind::Ball => ball::update(w),
        ModeKind::Heist => heist::update(w),
        ModeKind::Knockout => knockout::update(w),
    }
}
pub fn on_death(w: &mut World, i: usize) {
    match w.mode.kind() {
        ModeKind::Showdown => showdown::on_death(w, i),
        ModeKind::Gems => {
            let n = std::mem::take(&mut w.units[i].gems);
            w.scatter(w.units[i].pos, PickKind::Gem, n);
        }
        ModeKind::Ball => ball::drop(w, i),
        _ => {}
    }
}
pub fn ball_holder(w: &World) -> Option<usize> {
    match &w.mode {
        ModeState::Ball(b) => b.holder,
        _ => None,
    }
}

pub(crate) fn respawns(w: &mut World) {
    for i in 0..w.units.len() {
        if !w.units[i].alive {
            w.units[i].respawn -= DT;
            if w.units[i].respawn <= 0.0 {
                w.revive(i);
            }
        }
    }
}
pub(crate) fn finish(w: &mut World, winner: Option<u8>) {
    let rank = w.units.iter().map(|u| if winner.is_none_or(|t| t == u.team) { 1 } else { 2 }).collect();
    w.outcome = Some(Outcome { winner, rank });
}
pub(crate) fn compare(a: f32, b: f32) -> Option<u8> {
    if a > b { Some(0) } else if b > a { Some(1) } else { None }
}
/// Ramassage au contact : renvoie (combattant, type).
pub(crate) fn collect(w: &mut World) {
    let mut picks = std::mem::take(&mut w.pickups);
    picks.retain(|p| {
        let near = (0..w.units.len())
            .filter(|i| w.units[*i].alive)
            .map(|i| (w.units[i].pos.dist(p.pos), i))
            .min_by(|a, b| a.0.total_cmp(&b.0));
        let Some((_, i)) = near.filter(|n| n.0 < 0.75) else { return true };
        let u = &mut w.units[i];
        match p.kind {
            PickKind::Cube => {
                u.cubes += 1;
                u.stats.cubes += 1;
                u.max_hp += CUBE_HP;
                u.hp += CUBE_HP;
            }
            PickKind::Gem => {
                u.gems += 1;
                u.stats.gems += 1;
            }
        }
        false
    });
    w.pickups = picks;
}
/// Dégâts hors de la zone carrée, appliqués deux fois par seconde.
pub(crate) fn zone_damage(w: &mut World) {
    if w.tick % 15 != 0 {
        return;
    }
    let c = w.map.center();
    for i in 0..w.units.len() {
        let d = w.units[i].pos - c;
        if w.units[i].alive && d.x.abs().max(d.y.abs()) > w.zone {
            w.hurt(i, 500.0, None, 0);
        }
    }
}

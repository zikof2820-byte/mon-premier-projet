//! Ballon : premier à 2 buts, ou plus de buts au temps limite.
use super::*;
use crate::geom::*;
use crate::data::Tile;

pub const LIMIT: f32 = 150.0;
pub const KICK_SPEED: f32 = 12.0;
pub const KICK_RANGE: f32 = 8.0;
/// Demi-largeur du but.
pub const GOAL_HALF: f32 = 2.5;

#[derive(Clone, Debug, Default)]
pub struct Ball {
    pub pos: V2,
    pub vel: V2,
    pub holder: Option<usize>,
    pub last: Option<usize>,
    /// Empêche le tireur de reprendre aussitôt le ballon.
    pub lock: f32,
    pub score: [u32; 2],
}
/// Centre du but que l'équipe `t` défend.
pub fn own_goal(map: &crate::data::Map, t: u8) -> V2 {
    v2(map.w as f32 / 2.0, if t == 0 { map.h as f32 } else { 0.0 })
}
/// Un pas de ballon libre : décélération constante (portée v²/2a), rebond amorti sur les murs.
pub fn advance(map: &crate::data::Map, pos: &mut V2, vel: &mut V2) {
    let sp = (vel.len() - KICK_SPEED * KICK_SPEED / (2.0 * KICK_RANGE) * DT).max(0.0);
    *vel = vel.norm() * sp;
    // Le ballon peut franchir la ligne de but, seule ouverture du bord.
    let mouth = |p: V2| (p.x - map.w as f32 / 2.0).abs() < GOAL_HALF && (p.y < 0.0 || p.y >= map.h as f32);
    let solid = |p: V2| map.at(p) == Tile::Wall && !mouth(p);
    for _ in 0..2 {
        let d = *vel * (DT / 2.0);
        let nx = v2(pos.x + d.x, pos.y);
        if solid(nx) { vel.x *= -0.6 } else { *pos = nx }
        let ny = v2(pos.x, pos.y + d.y);
        if solid(ny) { vel.y *= -0.6 } else { *pos = ny }
    }
}
/// Équipe qui marque si le ballon est ici.
pub fn scored(map: &crate::data::Map, p: V2) -> Option<u8> {
    let wide = (p.x - map.w as f32 / 2.0).abs() < GOAL_HALF;
    if wide && p.y < 0.6 { Some(0) } else if wide && p.y > map.h as f32 - 0.6 { Some(1) } else { None }
}
pub fn reset(w: &mut World) {
    if let ModeState::Ball(b) = &mut w.mode {
        *b = Ball { pos: w.map.center(), score: b.score, ..Default::default() };
    }
    w.shots.clear();
    w.lobs.clear();
}
pub fn drop(w: &mut World, i: usize) {
    if let ModeState::Ball(b) = &mut w.mode {
        if b.holder == Some(i) {
            b.holder = None;
            b.vel = V2::default();
        }
    }
}
pub fn kick(w: &mut World, i: usize, aim: V2) {
    if let ModeState::Ball(b) = &mut w.mode {
        b.holder = None;
        b.last = Some(i);
        b.lock = 0.5;
        b.pos = w.units[i].pos;
        b.vel = aim.norm() * KICK_SPEED;
    }
}
pub fn update(w: &mut World) {
    respawns(w);
    let ModeState::Ball(mut b) = w.mode.clone() else { return };
    b.lock = (b.lock - DT).max(0.0);
    if let Some(h) = b.holder {
        b.pos = w.units[h].pos;
    } else {
        advance(&w.map, &mut b.pos, &mut b.vel);
        let take = (0..w.units.len())
            .filter(|i| w.units[*i].alive && w.units[*i].dash.is_none() && !(b.lock > 0.0 && b.last == Some(*i)))
            .map(|i| (w.units[i].pos.dist(b.pos), i))
            .min_by(|a, c| a.0.total_cmp(&c.0));
        if let Some((d, i)) = take {
            if d < 0.75 {
                b.holder = Some(i);
                b.last = Some(i);
                b.vel = V2::default();
            }
        }
    }
    let scorer = scored(&w.map, b.pos);
    if let Some(t) = scorer {
        b.score[t as usize] += 1;
        if let Some(l) = b.last.filter(|l| w.units[*l].team == t) {
            w.units[l].stats.goals += 1;
        }
    }
    let score = b.score;
    w.mode = ModeState::Ball(b);
    if scorer.is_some() {
        if score.iter().any(|s| *s >= 2) {
            finish(w, compare(score[0] as f32, score[1] as f32));
            return;
        }
        for i in 0..w.units.len() {
            w.revive(i);
        }
        reset(w);
    }
    if w.time() >= LIMIT {
        finish(w, compare(score[0] as f32, score[1] as f32));
    }
}

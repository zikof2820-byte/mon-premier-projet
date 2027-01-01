//! Collecte de gemmes : 10 gemmes tenues pendant 15 secondes.
use super::*;

pub const GOAL: u32 = 10;
pub const HOLD: f32 = 15.0;
pub const LIMIT: f32 = 180.0;

#[derive(Clone, Debug, Default)]
pub struct Gems {
    pub countdown: Option<(u8, f32)>,
    pub next: f32,
}
pub fn held(w: &World, team: u8) -> u32 {
    w.units.iter().filter(|u| u.team == team && u.alive).map(|u| u.gems).sum()
}
pub fn update(w: &mut World) {
    let ModeState::Gems(mut g) = w.mode.clone() else { return };
    respawns(w);
    g.next -= DT;
    if g.next <= 0.0 {
        g.next = 6.0;
        w.scatter(w.map.center(), PickKind::Gem, 1);
    }
    collect(w);
    let (a, b) = (held(w, 0), held(w, 1));
    let lead = if a >= GOAL && a > b { Some(0) } else if b >= GOAL && b > a { Some(1) } else { None };
    g.countdown = match (lead, g.countdown) {
        (Some(t), Some((u, s))) if t == u => Some((t, s - DT)),
        (Some(t), _) => Some((t, HOLD)),
        _ => None,
    };
    if let Some((t, s)) = g.countdown {
        if s <= 0.0 {
            finish(w, Some(t));
        }
    }
    if w.outcome.is_none() && w.time() >= LIMIT {
        finish(w, compare(a as f32, b as f32));
    }
    w.mode = ModeState::Gems(g);
}

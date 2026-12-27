//! Coffre : détruire celui d'en face, ou l'avoir le plus abîmé au temps limite.
use super::*;

pub const LIMIT: f32 = 150.0;
pub fn init(w: &mut World) {
    w.safes = (0..2).map(|t| Safe { team: t, pos: w.map.safes[t as usize], hp: 45000.0, max_hp: 45000.0 }).collect();
}
pub fn update(w: &mut World) {
    respawns(w);
    let (a, b) = (w.safes[0].hp, w.safes[1].hp);
    if a <= 0.0 || b <= 0.0 || w.time() >= LIMIT {
        finish(w, compare(a, b));
    }
}

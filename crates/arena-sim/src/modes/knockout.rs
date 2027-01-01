//! Élimination : manches sans réapparition, deux manches gagnantes.
use super::*;

pub const ROUND: f32 = 60.0;

#[derive(Clone, Debug, Default)]
pub struct Knockout {
    pub wins: [u32; 2],
    pub round: u32,
    pub t: f32,
}
pub fn update(w: &mut World) {
    let ModeState::Knockout(mut k) = w.mode.clone() else { return };
    k.t += DT;
    let full = w.map.h as f32 / 2.0;
    w.zone = full * (1.0 - ((k.t - 15.0) / (ROUND - 20.0)).clamp(0.0, 0.85));
    zone_damage(w);
    let sum = |t: u8| w.units.iter().filter(|u| u.team == t && u.alive).map(|u| u.hp / u.max_hp).sum::<f32>();
    let (a, b) = (sum(0), sum(1));
    if a <= 0.0 || b <= 0.0 || k.t >= ROUND {
        if let Some(t) = compare(a, b) {
            k.wins[t as usize] += 1;
        }
        k.round += 1;
        k.t = 0.0;
        if k.wins.iter().any(|v| *v >= 2) || k.round >= 5 {
            finish(w, compare(k.wins[0] as f32, k.wins[1] as f32));
        } else {
            w.shots.clear();
            w.lobs.clear();
            for i in 0..w.units.len() {
                w.revive(i);
            }
        }
    }
    w.mode = ModeState::Knockout(k);
}

//! Survie solo : caisses, cubes, zone qui rétrécit, classement.
use super::*;

pub const SHRINK_START: f32 = 25.0;
pub const SHRINK_END: f32 = 130.0;

pub fn init(w: &mut World) {
    w.crates = w.map.crates.iter().map(|p| Crate { pos: *p, hp: 4000.0 }).collect();
}
pub fn update(w: &mut World) {
    let full = w.map.w.max(w.map.h) as f32 / 2.0;
    let k = ((w.time() - SHRINK_START) / (SHRINK_END - SHRINK_START)).clamp(0.0, 1.0);
    w.zone = full * (1.0 - k);
    collect(w);
    zone_damage(w);
    let alive: Vec<usize> = (0..w.units.len()).filter(|i| w.units[*i].alive).collect();
    if alive.len() <= 1 {
        let n = w.units.len();
        let mut rank = vec![1u8; n];
        for (k, i) in w.fallen.iter().enumerate() {
            rank[*i] = (n - k) as u8;
        }
        w.outcome = Some(Outcome { winner: None, rank });
    }
}
pub fn on_death(w: &mut World, i: usize) {
    w.fallen.push(i);
    let n = (w.units[i].cubes / 2).max(1);
    w.scatter(w.units[i].pos, PickKind::Cube, n);
}

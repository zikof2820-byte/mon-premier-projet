//! Simulateur d'arène indépendant et déterministe. Il ignore tout de l'IA.
pub mod data;
pub mod geom;
pub mod modes;
pub mod observe;
pub mod world;

pub use data::{Effect, Fighter, Map, Tile};
pub use geom::{v2, Rng, V2};
pub use modes::{ModeKind, ModeState};
pub use observe::*;
pub use world::*;

use std::sync::Arc;

pub const FIGHTERS_JSON: &str = include_str!("../../../data/sim/fighters.json");
pub const MAPS_JSON: &str = include_str!("../../../data/sim/maps.json");

/// Données statiques partagées entre parties.
#[derive(Clone)]
pub struct Library {
    pub fighters: Arc<Vec<Fighter>>,
    pub maps: Vec<Arc<Map>>,
}
impl Library {
    pub fn load() -> Result<Self, String> {
        Ok(Self {
            fighters: Arc::new(data::parse_fighters(FIGHTERS_JSON)?),
            maps: data::parse_maps(MAPS_JSON)?.into_iter().map(Arc::new).collect(),
        })
    }
    pub fn map(&self, id: &str) -> Option<Arc<Map>> {
        self.maps.iter().find(|m| m.id == id).cloned()
    }
    pub fn fighter(&self, id: &str) -> Option<usize> {
        self.fighters.iter().position(|f| f.id == id)
    }
    pub fn maps_for(&self, mode: ModeKind) -> Vec<Arc<Map>> {
        self.maps.iter().filter(|m| m.solo == (mode == ModeKind::Showdown)).cloned().collect()
    }
}

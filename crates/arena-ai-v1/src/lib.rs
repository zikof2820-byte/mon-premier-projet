//! ARENA v1, FIGÉE le 27 décembre 2026. Ne pas modifier : elle sert de point de comparaison avant/après.
pub mod params;
pub mod percept;
pub mod pro;
pub mod tactics;

use arena_sim::{Action, Fighter, Map, Observation};
use std::sync::Arc;

pub use params::Params;
pub use pro::{ProAgent, Toggles};

#[derive(Clone)]
pub struct Know {
    pub fighters: Arc<Vec<Fighter>>,
    pub map: Arc<Map>,
}
pub trait Agent: Send {
    fn act(&mut self, obs: Observation) -> Action;
    fn explain(&self) -> String {
        String::new()
    }
}

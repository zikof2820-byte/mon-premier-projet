//! IA de combat. N'utilise que l'`Observation` : jamais l'état complet du monde.
pub mod baseline;
pub mod draft;
pub mod params;
pub mod percept;
pub mod pro;
pub mod tactics;

use arena_sim::{Action, Fighter, Map, Observation};
use std::sync::Arc;

pub use params::Params;
pub use pro::{ProAgent, Toggles};

/// Connaissances statiques qu'un joueur a avant la partie.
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

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    Pro,
    Random,
    Rusher,
    Ranged,
    /// Cible d'exercice : se promène sans jamais attaquer.
    Walker,
}
impl Kind {
    pub fn parse(s: &str) -> Option<Self> {
        [Kind::Pro, Kind::Random, Kind::Rusher, Kind::Ranged, Kind::Walker].into_iter().find(|k| k.id() == s)
    }
    pub fn id(self) -> &'static str {
        match self {
            Kind::Pro => "arena",
            Kind::Random => "aleatoire",
            Kind::Rusher => "fonceur",
            Kind::Ranged => "distance",
            Kind::Walker => "promeneur",
        }
    }
}

/// `delay` : retard de réaction en pas de simulation (6 = 200 ms).
pub fn make(kind: Kind, know: &Know, params: &Params, toggles: Toggles, delay: usize, seed: u64) -> Box<dyn Agent> {
    match kind {
        Kind::Pro => Box::new(ProAgent::new(know.clone(), params.clone(), toggles, delay, seed)),
        k => Box::new(baseline::Bot::new(k, know.clone(), delay, seed)),
    }
}

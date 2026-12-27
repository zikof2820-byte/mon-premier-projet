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
    /// Bot intermédiaire : anticipe en ligne droite, fait un pas de côté, se replie blessé.
    Tactic,
    /// ARENA v1, figée.
    V1,
    /// Cible d'exercice : se promène sans jamais attaquer.
    Walker,
}
impl Kind {
    pub fn parse(s: &str) -> Option<Self> {
        [Kind::Pro, Kind::Random, Kind::Rusher, Kind::Ranged, Kind::Tactic, Kind::V1, Kind::Walker].into_iter().find(|k| k.id() == s)
    }
    pub fn id(self) -> &'static str {
        match self {
            Kind::Pro => "arena",
            Kind::Random => "aleatoire",
            Kind::Rusher => "fonceur",
            Kind::Ranged => "distance",
            Kind::Tactic => "tacticien",
            Kind::V1 => "arena-v1",
            Kind::Walker => "promeneur",
        }
    }
}

struct Old(arena_ai_v1::ProAgent);
impl Agent for Old {
    fn act(&mut self, obs: Observation) -> Action {
        arena_ai_v1::Agent::act(&mut self.0, obs)
    }
    fn explain(&self) -> String {
        arena_ai_v1::Agent::explain(&self.0)
    }
}

/// `delay` : retard de réaction en pas de simulation (6 = 200 ms).
pub fn make(kind: Kind, know: &Know, params: &Params, toggles: Toggles, delay: usize, seed: u64) -> Box<dyn Agent> {
    match kind {
        Kind::Pro => Box::new(ProAgent::new(know.clone(), params.clone(), toggles, delay, seed)),
        Kind::V1 => {
            let k = arena_ai_v1::Know { fighters: know.fighters.clone(), map: know.map.clone() };
            let on = arena_ai_v1::Toggles { dodge: toggles.dodge, lead: toggles.lead };
            Box::new(Old(arena_ai_v1::ProAgent::new(k, Default::default(), on, delay, seed)))
        }
        k => Box::new(baseline::Bot::new(k, know.clone(), delay, seed)),
    }
}

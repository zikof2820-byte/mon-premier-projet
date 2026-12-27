//! Sélection de combattant apprise sur des parties simulées.
//! Chance de victoire = valeur sur la carte + synergies + contres, par mode.
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
pub struct ModeModel {
    /// Valeur de chaque combattant, par carte.
    pub base: BTreeMap<String, Vec<f32>>,
    /// `with[a][b]` : a et b dans la même équipe (symétrique).
    pub with: Vec<Vec<f32>>,
    /// `vs[a][b]` : a contre b (antisymétrique).
    pub vs: Vec<Vec<f32>>,
}
#[derive(Clone, Debug, Default, Serialize, Deserialize)]
pub struct Model {
    pub modes: BTreeMap<String, ModeModel>,
}
#[derive(Clone, Debug, Serialize)]
pub struct Pick {
    pub fighter: usize,
    /// Chance de victoire estimée pour l'équipe, choix compris.
    pub win: f32,
    pub map: f32,
    pub synergy: f32,
    pub counter: f32,
}
pub fn sigmoid(x: f32) -> f32 {
    1.0 / (1.0 + (-x).exp())
}
impl ModeModel {
    pub fn logit(&self, map: &str, a: &[usize], b: &[usize]) -> f32 {
        let side = |t: &[usize]| {
            let base = self.base.get(map);
            let mut s: f32 = t.iter().map(|f| base.map_or(0.0, |v| v[*f])).sum();
            for i in 0..t.len() {
                for j in 0..i {
                    s += self.with[t[i]][t[j]];
                }
            }
            s
        };
        side(a) - side(b) + a.iter().flat_map(|x| b.iter().map(move |y| (x, y))).map(|(x, y)| self.vs[*x][*y]).sum::<f32>()
    }
}
impl Model {
    pub fn trained() -> Self {
        serde_json::from_str(include_str!("../../../data/sim/draft.json")).expect("draft.json invalide")
    }
    /// Classe les combattants réellement disponibles, du meilleur au moins bon.
    pub fn rank(&self, mode: &str, map: &str, owned: &[usize], allies: &[usize], foes: &[usize]) -> Vec<Pick> {
        let Some(m) = self.modes.get(mode) else { return vec![] };
        let mut v: Vec<Pick> = owned.iter().map(|&f| {
            let team: Vec<usize> = allies.iter().copied().chain([f]).collect();
            Pick {
                fighter: f,
                win: sigmoid(m.logit(map, &team, foes)),
                map: m.base.get(map).map_or(0.0, |b| b[f]),
                synergy: allies.iter().map(|a| m.with[f][*a]).sum(),
                counter: foes.iter().map(|e| m.vs[f][*e]).sum(),
            }
        }).collect();
        v.sort_by(|a, b| b.win.total_cmp(&a.win));
        v
    }
}

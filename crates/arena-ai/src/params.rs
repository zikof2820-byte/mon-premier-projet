//! Paramètres réglables de l'IA, seule chose que l'entraînement modifie.
use serde::{Deserialize, Serialize};

macro_rules! params {
    ($($(#[$d:meta])* $n:ident = $v:expr),* $(,)?) => {
        #[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
        #[serde(default, deny_unknown_fields)]
        pub struct Params { $($(#[$d])* pub $n: f32),* }
        impl Default for Params { fn default() -> Self { Self { $($n: $v),* } } }
        impl Params {
            pub const NAMES: &'static [&'static str] = &[$(stringify!($n)),*];
            pub fn to_vec(&self) -> Vec<f32> { vec![$(self.$n),*] }
            pub fn from_vec(v: &[f32]) -> Self { let mut i = v.iter(); Self { $($n: *i.next().expect("taille")),* } }
        }
    };
}
params! {
    /// Attrait de l'objectif courant.
    goal = 1.0,
    /// Poids des dégâts évités.
    dodge = 10.0,
    /// Marge autour des tirs, en cases.
    margin = 0.25,
    /// Peur de la portée ennemie.
    threat = 2.0,
    /// Envie d'être à portée de tir.
    engage = 1.2,
    /// Mouvement latéral pour tromper la visée adverse.
    strafe = 0.35,
    /// Espacement entre alliés.
    spread = 0.25,
    /// Stabilité de la direction.
    inertia = 0.08,
    /// Part de la vitesse adverse prise en compte dans l'anticipation.
    lead = 1.0,
    /// Incertitude sur la position future de la cible.
    evade = 1.0,
    /// Chance minimale de toucher avec 3, 2 et 1 munitions.
    fire3 = 0.30,
    fire2 = 0.42,
    fire1 = 0.55,
    /// Chance minimale de toucher pour un Super.
    super_min = 0.55,
    /// Part de vie sous laquelle l'IA se replie, puis reprend le combat.
    retreat = 0.42,
    resume = 0.70,
    /// Rapport de force minimal pour chercher un combat.
    advantage = 1.0,
    /// Prime à la cible presque éliminée.
    finish = 1.0,
    /// Distance de combat préférée, en part de la portée.
    prefer = 0.82,
    /// Prudence en survie solo.
    solo_caution = 2.0,
    /// Prudence en repli, avec ou vers le ballon, à l'assaut du coffre.
    fear_retreat = 2.0,
    fear_ball = 1.2,
    fear_siege = 1.1,
    /// Priorité donnée aux objectifs de chaque mode face au combat.
    w_gems = 1.0,
    w_ball = 1.7,
    w_heist = 1.4,
    /// Changements d'appui : délai minimal, part aléatoire (images), probabilité.
    juke_min = 8.0,
    juke_span = 18.0,
    juke = 0.6,
    /// Rester à couvert tant que les munitions manquent.
    cover = 0.15,
    /// Concentrer les tirs de l'équipe sur une même cible.
    focus = 0.15,
    /// Rester à portée d'aide des alliés.
    group = 0.05,
    /// Profiter d'un adversaire à court de munitions.
    punish = 0.2,
    /// Vitesse d'apprentissage des habitudes adverses, et poids donné à la réussite de nos tirs précédents.
    learn = 0.006,
    trust = 0.4,
    /// Part de vie sous laquelle un soin personnel est utilisé.
    gad_heal = 0.55,
    /// Dégâts imminents, en part de vie, qui justifient un bouclier.
    gad_shield = 0.12,
    /// Distance sous laquelle un blessé accélère pour fuir.
    gad_flee = 6.0,
    /// Part de vie de la cible qu'une ruée doit pouvoir retirer.
    dash_burst = 0.75,
    /// Avantage qui autorise une ruée d'engagement.
    dash_adv = 1.5,
    /// Gain de soin de zone attendu, en part du soin maximal.
    heal_area = 1.1,
}
impl Params {
    pub fn from_json(s: &str) -> Result<Self, String> {
        let p: Self = serde_json::from_str(s).map_err(|e| e.to_string())?;
        if p.to_vec().iter().any(|v| !v.is_finite()) {
            return Err("paramètre non fini".into());
        }
        Ok(p)
    }
    /// Version promue par le dernier entraînement.
    pub fn trained() -> Self {
        Self::from_json(include_str!("../../../data/sim/params.json")).expect("params.json invalide")
    }
}

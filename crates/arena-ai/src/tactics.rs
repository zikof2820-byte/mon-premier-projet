//! Objectifs propres à chaque mode. Rend des intentions notées ; le combat reste commun.
use crate::percept::Track;
use crate::{Know, Params};
use arena_sim::*;

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Intent {
    Retreat,
    Fight,
    Collect,
    Break,
    Hold,
    Zone,
    Carry,
    Chase,
    Defend,
    Siege,
    Support,
    Hide,
}
impl Intent {
    pub fn label(self) -> &'static str {
        match self {
            Intent::Retreat => "repli",
            Intent::Fight => "combat",
            Intent::Collect => "ramasser",
            Intent::Break => "caisse",
            Intent::Hold => "tenir la zone",
            Intent::Zone => "rejoindre la zone sûre",
            Intent::Carry => "porter le ballon",
            Intent::Chase => "reprendre le ballon",
            Intent::Defend => "défendre",
            Intent::Siege => "attaquer le coffre",
            Intent::Support => "soutenir un allié",
            Intent::Hide => "se cacher",
        }
    }
}
/// `stop` : distance à laquelle l'objectif est considéré atteint.
#[derive(Clone, Copy, Debug)]
pub struct Goal {
    pub intent: Intent,
    pub pos: V2,
    pub stop: f32,
    pub score: f32,
}

pub struct Ctx<'a> {
    pub o: &'a Observation,
    pub k: &'a Know,
    pub p: &'a Params,
    pub foes: &'a [Track],
    /// Rapport de force local : > 1 favorable.
    pub adv: f32,
    pub range: f32,
    pub hurt: bool,
    /// Jeu d'équipe actif (coupe-circuit de mesure).
    pub team: bool,
}

pub fn dps(f: &Fighter, cubes: u32) -> f32 {
    f.attack.full_damage() * (1.0 + CUBE_DMG * cubes as f32) / f.reload
}

impl Ctx<'_> {
    fn me(&self) -> V2 {
        self.o.me.pos
    }
    fn danger(&self, p: V2) -> f32 {
        self.foes.iter().map(|t| {
            let r = self.k.fighters[t.fighter].attack.range();
            ((r + 1.5 - t.pos.dist(p)) / r).clamp(0.0, 1.0)
        }).sum()
    }
    /// Suis-je l'allié valide le plus proche de ce point ?
    fn closest(&self, p: V2) -> bool {
        let d = self.me().dist(p);
        !self.team || !self.o.allies.iter().any(|a| a.hp > a.max_hp * 0.3 && a.pos.dist(p) + 0.3 < d)
    }
    fn zone_margin(&self, p: V2) -> f32 {
        let d = p - self.k.map.center();
        self.o.zone - d.x.abs().max(d.y.abs())
    }
    /// Direction de mon camp : +1 en bas (équipe 0), -1 en haut.
    fn home(&self) -> f32 {
        if self.o.me.team == 0 { 1.0 } else { -1.0 }
    }
    fn open(&self, p: V2) -> V2 {
        // Case praticable la plus proche du point voulu.
        let m = &self.k.map;
        let p = v2(p.x.clamp(0.5, m.w as f32 - 0.5), p.y.clamp(0.5, m.h as f32 - 0.5));
        let mut best = (f32::INFINITY, self.me());
        for dy in -3..=3 {
            for dx in -3..=3 {
                let q = v2(p.x.floor() + 0.5 + dx as f32, p.y.floor() + 0.5 + dy as f32);
                if m.walkable(q.x.floor() as i32, q.y.floor() as i32) && q.dist(p) < best.0 {
                    best = (q.dist(p), q);
                }
            }
        }
        best.1
    }
    fn refuge(&self) -> V2 {
        let me = self.me();
        let mut best = (f32::NEG_INFINITY, me);
        for r in [4.0, 7.0] {
            for i in 0..12 {
                let p = me + v2(r, 0.0).rot(i as f32 * std::f32::consts::TAU / 12.0);
                if !self.k.map.fits(p, BODY) {
                    continue;
                }
                let away = self.foes.iter().map(|t| t.pos.dist(p) - t.pos.dist(me) * 0.5).fold(12.0, f32::min);
                let covered = self.foes.iter().filter(|t| !self.k.map.los(t.pos, p)).count() as f32;
                let mut s = away + covered * 1.5 + if self.k.map.at(p) == Tile::Bush { 1.0 } else { 0.0 };
                if matches!(self.o.mode, ModeKind::Showdown | ModeKind::Knockout) {
                    s += (self.zone_margin(p) - 2.0).min(0.0) * 6.0;
                }
                if self.o.mode != ModeKind::Showdown {
                    s += (p.y - me.y) * self.home() * 0.3;
                }
                s -= self.foes.iter().filter(|t| (t.pos - me).norm().dot((p - me).norm()) > 0.5).count() as f32 * 3.0;
                if s > best.0 {
                    best = (s, p);
                }
            }
        }
        best.1
    }
    /// Valeur d'une cible : proche, blessée, isolée, porteuse d'objectif.
    fn prey(&self) -> Option<(&Track, f32)> {
        self.foes.iter().map(|t| {
            let mut s = 1.0 - t.pos.dist(self.me()) * 0.06 + (1.0 - t.hp / t.max_hp) * self.p.finish + t.gems as f32 * 0.12;
            // Tir groupé : toute l'équipe applique la même règle, donc converge sur la même cible.
            if self.team {
                s += self.o.allies.iter().filter(|a| a.pos.dist(t.pos) < self.k.fighters[a.fighter].attack.range() + 1.0).count() as f32 * self.p.focus;
            }
            // Sans munitions, il ne peut pas répondre.
            s += (1.0 - t.ammo).max(0.0) * self.p.punish;
            if !t.visible {
                s -= 0.4;
            }
            (t, s)
        }).max_by(|a, b| a.1.total_cmp(&b.1))
    }
}

pub fn goals(c: &Ctx) -> Vec<Goal> {
    let mut g = vec![];
    let me = c.me();
    let pref = c.range * c.p.prefer;
    if c.hurt && !c.foes.is_empty() {
        g.push(Goal { intent: Intent::Retreat, pos: c.refuge(), stop: 0.5, score: 2.2 });
    }
    if let Some((t, s)) = c.prey() {
        let caution = if c.o.mode == ModeKind::Showdown { c.p.solo_caution } else { 1.0 };
        let will = (c.adv / (c.p.advantage * caution)).min(1.6);
        g.push(Goal { intent: Intent::Fight, pos: t.pos, stop: pref, score: s * will });
    }
    match c.o.mode {
        ModeKind::Showdown => showdown(c, &mut g),
        ModeKind::Gems => gems(c, &mut g),
        ModeKind::Ball => ball(c, &mut g),
        ModeKind::Heist => heist(c, &mut g),
        ModeKind::Knockout => knockout(c, &mut g),
    }
    let w = match c.o.mode {
        ModeKind::Gems => c.p.w_gems,
        ModeKind::Ball => c.p.w_ball,
        ModeKind::Heist => c.p.w_heist,
        _ => 1.0,
    };
    for x in &mut g {
        if !matches!(x.intent, Intent::Fight | Intent::Retreat) {
            x.score *= w;
        }
    }
    if g.is_empty() {
        g.push(Goal { intent: Intent::Hold, pos: me, stop: 1.0, score: 0.1 });
    }
    g
}

fn showdown(c: &Ctx, g: &mut Vec<Goal>) {
    let me = c.me();
    let center = c.k.map.center();
    let margin = c.zone_margin(me);
    if margin < 2.5 {
        g.push(Goal { intent: Intent::Zone, pos: c.open(center), stop: 1.0, score: 1.2 + (2.5 - margin).min(3.0) });
    }
    for p in &c.o.pickups {
        if c.zone_margin(*p) > 0.5 {
            g.push(Goal { intent: Intent::Collect, pos: *p, stop: 0.0, score: 1.9 - me.dist(*p) * 0.09 - c.danger(*p) * 0.7 / c.adv.max(0.5) });
        }
    }
    for p in &c.o.crates {
        if c.zone_margin(*p) > 1.5 {
            g.push(Goal { intent: Intent::Break, pos: *p, stop: c.range * 0.6, score: 1.35 - me.dist(*p) * 0.06 - c.danger(*p) * 0.8 / c.adv.max(0.5) });
        }
    }
    // Rien d'utile : attendre à couvert, là où la zone ne viendra pas tout de suite.
    let mut best = (0.45f32, None);
    for i in 0..16 {
        let p = me + v2(if i < 8 { 3.0 } else { 6.5 }, 0.0).rot(i as f32 * std::f32::consts::TAU / 8.0);
        if c.k.map.fits(p, BODY) && c.k.map.at(p) == Tile::Bush && c.zone_margin(p) > 3.0 {
            let s = 0.75 - me.dist(p) * 0.03 - c.danger(p) * 0.4;
            if s > best.0 {
                best = (s, Some(p));
            }
        }
    }
    if c.k.map.at(me) == Tile::Bush && margin > 2.5 {
        best = (0.8, Some(me));
    }
    match best.1 {
        Some(p) => g.push(Goal { intent: Intent::Hide, pos: p, stop: 0.6, score: best.0 }),
        None => g.push(Goal { intent: Intent::Zone, pos: c.open(center), stop: (c.o.zone * 0.5).max(1.0), score: 0.4 }),
    }
}

fn gems(c: &Ctx, g: &mut Vec<Goal>) {
    let me = c.me();
    let center = c.k.map.center();
    let mine = c.o.me.gems;
    let top = c.o.allies.iter().map(|a| a.gems).max().unwrap_or(0);
    let carrier = mine >= 3 && mine >= top;
    let winning = c.o.countdown.is_some_and(|x| x.0);
    let losing = c.o.countdown.is_some_and(|x| !x.0);
    for p in &c.o.pickups {
        // Le porteur ramasse en priorité, sauf danger ; sinon l'allié le plus proche.
        let turn = if carrier { 0.25 } else if c.closest(*p) { 0.15 } else { -0.7 };
        g.push(Goal { intent: Intent::Collect, pos: *p, stop: 0.0, score: 1.75 + turn - me.dist(*p) * 0.07 - c.danger(*p) * 0.45 / c.adv.max(0.5) });
    }
    if carrier && (winning || mine >= 5) {
        let back = if winning { 11.0 } else { 5.0 };
        g.push(Goal { intent: Intent::Retreat, pos: c.open(center + v2(0.0, back * c.home())), stop: 1.0, score: if winning { 2.6 } else { 1.3 } });
    } else if winning {
        // Écran entre le porteur et les adversaires.
        if let Some(a) = c.o.allies.iter().max_by_key(|a| a.gems) {
            g.push(Goal { intent: Intent::Support, pos: c.open(a.pos - v2(0.0, 3.0 * c.home())), stop: 1.5, score: 1.5 });
        }
    }
    if losing {
        if let Some(t) = c.foes.iter().filter(|t| t.gems > 0).max_by_key(|t| t.gems) {
            g.push(Goal { intent: Intent::Fight, pos: t.pos, stop: c.range * 0.6, score: 2.4 });
        } else {
            g.push(Goal { intent: Intent::Fight, pos: c.open(center - v2(0.0, 9.0 * c.home())), stop: 1.0, score: 1.6 });
        }
    }
    // Contrôle du centre : chacun sa largeur, les longues portées un peu en retrait.
    let slot = c.o.allies.iter().filter(|a| a.id < c.o.me.id).count() as f32 - 1.0;
    let depth = (c.range * 0.45).clamp(1.0, 3.8);
    g.push(Goal { intent: Intent::Hold, pos: c.open(center + v2(slot * 4.0, depth * c.home())), stop: 1.2, score: 0.8 });
}

fn ball(c: &Ctx, g: &mut Vec<Goal>) {
    let me = c.me();
    let Some(b) = &c.o.ball else { return };
    let enemy_goal = modes::ball::own_goal(&c.k.map, 1 - c.o.me.team);
    let mine = modes::ball::own_goal(&c.k.map, c.o.me.team);
    let at = c.open(b.pos + b.vel * 0.3);
    if b.holder == Some(c.o.me.id) {
        g.push(Goal { intent: Intent::Carry, pos: c.open(enemy_goal), stop: 0.0, score: 3.0 });
        return;
    }
    let ally_has = c.o.allies.iter().find(|a| b.holder == Some(a.id));
    match (b.holder, ally_has) {
        (None, _) => {
            let s = if c.closest(at) { 2.0 } else { 0.7 };
            g.push(Goal { intent: Intent::Chase, pos: at, stop: 0.0, score: s - c.danger(at) * 0.15 });
        }
        (Some(_), Some(a)) => {
            // Précéder le porteur, décalé, pour ouvrir la voie et recevoir la passe.
            let side = if a.id < c.o.me.id { 3.0 } else { -3.0 };
            let p = a.pos + v2(side, -4.0 * c.home());
            g.push(Goal { intent: Intent::Support, pos: c.open(p), stop: 1.0, score: 1.3 });
        }
        (Some(_), None) => {
            g.push(Goal { intent: Intent::Defend, pos: at, stop: c.range * 0.55, score: 2.1 });
        }
    }
    // Le plus en retrait garde le but.
    let last = !c.o.allies.iter().any(|a| (a.pos.y - me.y) * c.home() > 0.0);
    if last && ally_has.is_none() && !c.closest(at) {
        let p = mine + (at - mine) * 0.45;
        g.push(Goal { intent: Intent::Defend, pos: c.open(p), stop: 1.0, score: 1.35 });
    }
}

fn heist(c: &Ctx, g: &mut Vec<Goal>) {
    let me = c.me();
    let Some(own) = c.o.safes.iter().find(|s| s.mine) else { return };
    let Some(foe) = c.o.safes.iter().find(|s| !s.mine) else { return };
    // Défendre seulement si les alliés sur place ne suffisent pas, et si l'on peut arriver à temps.
    let raiders = c.foes.iter().filter(|t| t.pos.dist(own.pos) < 9.0).count() as f32;
    let guards = c.o.allies.iter().filter(|a| a.pos.dist(own.pos) < 9.0).count() as f32;
    if raiders > guards {
        let urgent = 1.0 + (1.0 - own.frac) * 0.6;
        g.push(Goal { intent: Intent::Defend, pos: c.open(own.pos), stop: 4.0, score: 1.9 * urgent - me.dist(own.pos) * 0.05 });
    }
    let race = (1.0 - foe.frac) * 0.6;
    g.push(Goal { intent: Intent::Siege, pos: c.open(foe.pos), stop: (c.range * 0.8).max(1.2), score: 1.45 + race });
}

fn knockout(c: &Ctx, g: &mut Vec<Goal>) {
    let me = c.me();
    let center = c.k.map.center();
    let m = c.zone_margin(me);
    if m < 2.0 {
        g.push(Goal { intent: Intent::Zone, pos: c.open(center), stop: 1.0, score: 1.6 + (2.0 - m) });
    }
    let slot = c.o.allies.iter().filter(|a| a.id < c.o.me.id).count() as f32 - 1.0;
    g.push(Goal { intent: Intent::Hold, pos: c.open(center + v2(slot * 4.0, (c.range * 0.5).max(2.0) * c.home())), stop: 1.2, score: 0.7 });
}

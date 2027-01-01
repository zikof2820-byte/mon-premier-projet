//! ARENA : perception -> prédiction -> intention -> déplacement, tir, Super, gadget.
use crate::percept::*;
use crate::tactics::*;
use crate::{Agent, Know, Params};
use arena_sim::*;

/// Coupe-circuits, pour mesurer l'apport de chaque compétence.
#[derive(Clone, Copy, Debug)]
pub struct Toggles {
    pub dodge: bool,
    pub lead: bool,
    /// Apprendre les habitudes de chaque adversaire pendant la partie.
    pub adapt: bool,
    /// Tir groupé, partage des rôles, entraide.
    pub team: bool,
    /// Super et gadgets.
    pub power: bool,
}
impl Default for Toggles {
    fn default() -> Self {
        Self { dodge: true, lead: true, adapt: true, team: true, power: true }
    }
}

pub struct ProAgent {
    know: Know,
    p: Params,
    on: Toggles,
    seen: Perception,
    rng: Rng,
    prev: V2,
    side: f32,
    flip: u32,
    hurt: bool,
    intent: Intent,
    why: Vec<(Intent, f32)>,
}

const DIRS: usize = 16;

impl ProAgent {
    pub fn new(know: Know, p: Params, on: Toggles, delay: usize, seed: u64) -> Self {
        let mut seen = Perception::new(delay, on.adapt);
        seen.rate = p.learn;
        Self {
            know, p, on, seen, rng: Rng(seed), prev: V2::default(), side: 1.0, flip: 0,
            hurt: false, intent: Intent::Hold, why: vec![],
        }
    }

    /// Distance de marche jusqu'à l'objectif, lissée entre les cases.
    fn walk_dist(&self, p: V2, goal: V2) -> f32 {
        if p.dist(goal) < 1.5 {
            return p.dist(goal);
        }
        let f = self.know.map.dist_field(goal);
        let (x0, y0) = ((p.x - 0.5).floor(), (p.y - 0.5).floor());
        let (fx, fy) = (p.x - 0.5 - x0, p.y - 0.5 - y0);
        let here = f[self.know.map.idx(p)];
        let at = |x: f32, y: f32| {
            let d = if self.know.map.walkable(x as i32, y as i32) { f[self.know.map.idx(v2(x + 0.5, y + 0.5))] } else { f32::INFINITY };
            if d.is_finite() { d } else { here + 1.0 }
        };
        let top = at(x0, y0) * (1.0 - fx) + at(x0 + 1.0, y0) * fx;
        let low = at(x0, y0 + 1.0) * (1.0 - fx) + at(x0 + 1.0, y0 + 1.0) * fx;
        top * (1.0 - fy) + low * fy
    }

    /// Dégâts attendus des tirs en vol si l'on suit `v1` jusqu'à `turn` secondes, puis `v2`.
    fn incoming(&self, o: &Observation, shots: &[(&ShotObs, f32)], v1: V2, v2: V2, turn: f32) -> f32 {
        let me = o.me.pos;
        let bend = me + v1 * turn;
        let m = self.p.margin.max(0.02);
        let mut sum = 0.0;
        for (s, reach) in shots {
            let tmax = reach / s.vel.len();
            let rel = me - s.pos;
            // Plus courte distance entre deux mobiles en ligne droite, sur chaque segment.
            let near = |rel: V2, v: V2, span: f32| {
                let dv = v - s.vel;
                let t = (-rel.dot(dv) / dv.dot(dv).max(1e-4)).clamp(0.0, span);
                (rel + dv * t).len()
            };
            let mut gap = near(rel, v1, tmax.min(turn));
            if tmax > turn {
                gap = gap.min(near(bend - (s.pos + s.vel * turn), v2, tmax - turn));
            }
            let miss = gap - s.radius - UNIT_R;
            sum += s.damage * if miss < 0.0 { 1.0 } else { (1.0 - miss / m).clamp(0.0, 1.0) };
        }
        for l in &o.lobs {
            let at = if l.t < turn { me + v1 * l.t } else { bend + v2 * (l.t - turn) };
            let miss = at.dist(l.to) - l.radius - UNIT_R * 0.5;
            // Préférer sortir franchement : gradient à l'intérieur de l'impact.
            sum += l.damage * if miss < 0.0 { 1.0 - miss * 0.15 } else { (1.0 - miss / m).clamp(0.0, 1.0) * 0.5 };
        }
        sum
    }
    /// Tirs capables de m'atteindre, avec la distance qui leur reste avant un mur.
    fn reaching<'a>(&self, o: &'a Observation, speed: f32) -> Vec<(&'a ShotObs, f32)> {
        o.shots.iter().filter_map(|s| {
            let (rel, v) = (o.me.pos - s.pos, s.vel.len());
            // Écart minimal à la trajectoire, compte tenu de ce que je peux parcourir.
            let near = |reach: f32| {
                let t = (rel.dot(s.vel) / (v * v)).clamp(0.0, reach / v);
                (rel - s.vel * t).len() < s.radius + UNIT_R + self.p.margin + speed * reach / v
            };
            if !near(s.left) {
                return None;
            }
            let reach = self.know.map.ray(s.pos, s.vel.norm(), s.left);
            near(reach).then_some((s, reach))
        }).collect()
    }
    /// Meilleure suite possible après un premier mouvement `v` : continuer, s'arrêter ou bifurquer.
    fn best_dodge(&self, o: &Observation, walls: &[(&ShotObs, f32)], v: V2, speed: f32) -> f32 {
        let turn = 0.2;
        let bend = o.me.pos + v * turn;
        let mut best = self.incoming(o, walls, v, v, turn);
        let d = v.norm();
        for w in [V2::default(), d.perp(), d.perp() * -1.0, d * -1.0] {
            if best <= 0.0 {
                break;
            }
            let w = w * speed;
            if self.know.map.fits(bend + w * 0.25, BODY) {
                best = best.min(self.incoming(o, walls, v, w, turn));
            }
        }
        best
    }

    /// Chance de toucher et point visé pour un effet offensif.
    fn shot(&self, o: &Observation, e: &Effect, t: &Track) -> Option<(V2, f32, f32)> {
        let trust = if self.on.adapt { t.trust().powf(self.p.trust) } else { 1.0 };
        self.raw_shot(o, e, t).map(|(v, p, time)| (v, (p * trust).min(1.0), time))
    }
    fn raw_shot(&self, o: &Observation, e: &Effect, t: &Track) -> Option<(V2, f32, f32)> {
        let me = o.me.pos;
        let (aim, time) = intercept(&self.know.map, me, e, t, if self.on.lead { self.p.lead } else { 0.0 });
        let d = aim.dist(me);
        if !t.visible && self.know.map.at(t.pos) != Tile::Bush {
            return None;
        }
        let clear = self.know.map.los(me, aim);
        // Écart probable, appris sur cet adversaire.
        let drift = self.p.evade * self.know.fighters[t.fighter].speed * t.drift(t.lag + time);
        // Largeur utile de l'attaque à l'arrivée, contre dérive possible de la cible.
        let half = match *e {
            Effect::Shot { range, radius, count, spread_deg, .. } => {
                if d > range + 0.2 || !clear {
                    return None;
                }
                let fan = d * (spread_deg.to_radians() / 2.0).tan();
                // Dans l'éventail, seule une partie des plombs touche.
                let share = if count > 1 { ((radius + UNIT_R) * 2.0 / (2.0 * fan + 0.01)).min(1.0) } else { 1.0 };
                let half = radius + UNIT_R + fan * 0.5;
                let p = (half / (drift + 0.25)).min(1.0) * share.max(0.3);
                return Some((aim - me, p * if t.visible { 1.0 } else { 0.4 }, time));
            }
            Effect::Lob { range, radius, .. } => {
                if d > range + radius * 0.6 {
                    return None;
                }
                radius + UNIT_R * 0.5
            }
            Effect::Melee { range, .. } => {
                return (d < range + UNIT_R - 0.15 && clear).then_some((aim - me, 0.95, 0.0));
            }
            Effect::Dash { range, radius, .. } => {
                if d > range || !clear {
                    return None;
                }
                radius + UNIT_R
            }
            _ => return None,
        };
        Some((aim - me, (half / (drift + 0.3)).min(1.0) * if t.visible { 1.0 } else { 0.4 }, time))
    }

    fn decide(&mut self, o: &Observation) -> Action {
        let k = self.know.clone();
        let me = &o.me;
        let f = &k.fighters[me.fighter];
        let range = f.attack.range();
        let foes = self.seen.tracks.clone();
        let speed = f.speed * me.haste;

        // Rapport de force : vie x dégâts de chaque camp autour de moi.
        let power = |f: &Fighter, hp: f32, cubes: u32| (hp * dps(f, cubes)).sqrt();
        let mut ours = power(f, me.hp, me.cubes) * (0.6 + 0.4 * me.ammo / MAX_AMMO) * (1.0 + 0.2 * (me.charge >= 1.0) as u8 as f32);
        for a in o.allies.iter().filter(|a| a.pos.dist(me.pos) < 7.0) {
            ours += 0.8 * power(&k.fighters[a.fighter], a.hp, a.cubes);
        }
        let theirs: f32 = foes.iter().filter(|t| t.pos.dist(me.pos) < 9.0)
            .map(|t| power(&k.fighters[t.fighter], t.hp, t.cubes) * (0.6 + 0.4 * t.ammo / MAX_AMMO)).sum();
        let adv = if theirs > 0.0 { (ours / theirs).clamp(0.2, 3.0) } else { 3.0 };

        let frac = me.hp / me.max_hp;
        self.hurt = if self.hurt { frac < self.p.resume } else { frac < self.p.retreat };
        let threatened = foes.iter().any(|t| t.pos.dist(me.pos) < k.fighters[t.fighter].attack.range() + 3.0);
        // Achever une cible plus faible vaut mieux que fuir.
        let hurt = self.hurt && threatened && adv < 1.8;

        let ctx = Ctx { o, k: &k, p: &self.p, foes: &foes, adv, range, hurt, team: self.on.team };
        let mut gs = goals(&ctx);
        for g in &mut gs {
            if g.intent == self.intent {
                g.score += 0.15;
            }
        }
        gs.sort_by(|a, b| b.score.total_cmp(&a.score));
        let goal = gs[0];
        self.intent = goal.intent;
        self.why = gs.iter().fold(vec![], |mut v: Vec<(Intent, f32)>, g| {
            if !v.iter().any(|x| x.0 == g.intent) {
                v.push((g.intent, g.score));
            }
            v
        });

        let mut a = Action { mv: self.steer(o, &foes, &goal, adv, speed, range), ..Default::default() };
        let holding = o.ball.as_ref().is_some_and(|b| b.holder == Some(me.id));
        if holding {
            a.fire = self.kick(o, &foes);
        } else {
            self.shoot(o, &foes, &goal, f, adv, &mut a);
        }
        a.gadget = self.gadget(o, &foes, f, hurt);
        a
    }

    fn steer(&mut self, o: &Observation, foes: &[Track], goal: &Goal, adv: f32, speed: f32, range: f32) -> V2 {
        let k = self.know.clone();
        let map = &k.map;
        let me = o.me.pos;
        let p = &self.p;
        if o.tick >= self.flip {
            self.flip = o.tick + p.juke_min as u32 + self.rng.below(p.juke_span as usize + 1) as u32;
            if self.rng.f() < p.juke {
                self.side = -self.side;
            }
        }
        let walls = self.reaching(o, speed);
        let near: Vec<(&Track, f32, f32)> = foes.iter().filter(|t| t.pos.dist(me) < 13.0).map(|t| {
            let f = &k.fighters[t.fighter];
            (t, f.attack.range(), f.attack.full_damage() * (1.0 + CUBE_DMG * t.cubes as f32))
        }).collect();
        let closest = near.iter().min_by(|a, b| a.0.pos.dist(me).total_cmp(&b.0.pos.dist(me)));
        let here = self.walk_dist(me, goal.pos);
        // Arrivé à distance voulue avec vue dégagée : l'objectif n'attire plus.
        let arrived = here <= goal.stop && (goal.stop < 1.6 || map.los(me, goal.pos));
        let fear = match goal.intent {
            Intent::Retreat => self.p.fear_retreat,
            Intent::Carry | Intent::Chase => self.p.fear_ball,
            Intent::Siege => self.p.fear_siege,
            _ => 1.0,
        } / adv.sqrt() * (1.0 + p.cover * (1.0 - o.me.ammo.min(1.0)));
        let horizon = 0.45;
        let mut best = (f32::NEG_INFINITY, V2::default());
        for i in 0..=DIRS {
            let d = if i == DIRS { V2::default() } else { v2(1.0, 0.0).rot(i as f32 * std::f32::consts::TAU / DIRS as f32) };
            let next = predict(map, me, d * (speed * horizon));
            let real = (next - me) * (1.0 / horizon); // vitesse effective, murs compris
            let mut s = d.dot(self.prev) * p.inertia;
            if !arrived {
                s += p.goal * (here - self.walk_dist(next, goal.pos)) / (speed * horizon);
            } else if goal.stop < 1.6 {
                s -= 0.3 * next.dist(me);
            }
            if self.on.dodge {
                s -= p.dodge * self.best_dodge(o, &walls, real, speed) / o.me.hp.max(1.0);
            }
            for (t, r, dmg) in &near {
                let dist = t.pos.dist(next);
                let lob = matches!(k.fighters[t.fighter].attack, Effect::Lob { .. });
                let eng = goal.intent != Intent::Retreat && goal.intent != Intent::Carry && dist < range;
                let sight = (eng || (dist < r + 1.0 && !lob)) && map.los(t.pos, next);
                if dist < r + 1.0 && (lob || sight) {
                    let depth = ((r + 1.0 - dist) / 1.5).min(1.0) * (0.6 + 0.4 * (1.0 - dist / (r + 1.0)));
                    s -= p.threat * fear * depth * (0.3 + 0.7 * t.ammo.min(1.0)) * (dmg / o.me.hp.max(1.0)).min(1.0);
                }
                if eng && sight {
                    s += p.engage * adv.min(1.5) * (k.fighters[o.me.fighter].attack.full_damage() / t.hp.max(1.0)).min(1.0);
                }
            }
            if let Some((t, r, _)) = closest {
                if t.pos.dist(me) < r + 1.5 {
                    s += p.strafe * d.dot((t.pos - me).norm().perp()) * self.side;
                }
            }
            for a in &o.allies {
                s -= p.spread * (1.0 - a.pos.dist(next) / 2.0).max(0.0);
            }
            if self.on.team && !near.is_empty() {
                if let Some(d) = o.allies.iter().map(|a| a.pos.dist(next)).min_by(f32::total_cmp) {
                    s -= p.group * ((d - 4.0) / 3.0).clamp(0.0, 1.5);
                }
            }
            if matches!(o.mode, ModeKind::Showdown | ModeKind::Knockout) {
                let c = next - map.center();
                s -= (c.x.abs().max(c.y.abs()) - o.zone + 0.7).clamp(0.0, 2.0);
            }
            if s > best.0 {
                best = (s, d);
            }
        }
        self.prev = best.1;
        best.1
    }

    fn shoot(&mut self, o: &Observation, foes: &[Track], goal: &Goal, f: &Fighter, adv: f32, a: &mut Action) {
        let me = &o.me;
        let boost = 1.0 + CUBE_DMG * me.cubes as f32;
        if me.charge >= 1.0 && !me.busy && self.on.power {
            a.sup = self.super_aim(o, foes, goal, &f.sup, adv, boost);
        }
        if !me.ready || me.ammo < 1.0 || me.busy {
            return;
        }
        let p = self.p.clone();
        let need = if me.ammo >= 2.9 { p.fire3 } else if me.ammo >= 2.0 { p.fire2 } else { p.fire1 };
        let dmg = f.attack.full_damage() * boost;
        let mut best = (0.0, None, (0, 0.0, 0.0));
        for t in foes {
            let Some((aim, hit, time)) = self.shot(o, &f.attack, t) else { continue };
            let kill = if dmg * hit >= t.hp * 0.8 { p.finish } else { 0.0 };
            let press = if goal.intent == Intent::Retreat { 0.1 } else { 0.0 };
            if hit + kill * 0.25 + press + (1.0 - t.ammo).max(0.0) * p.punish * 0.1 < need {
                continue;
            }
            let v = hit * (dmg / t.hp.max(1.0)).min(1.0) + kill + t.gems as f32 * 0.03;
            if v > best.0 {
                best = (v, Some(aim), (t.id, time, hit / if self.on.adapt { t.trust().powf(self.p.trust) } else { 1.0 }));
            }
        }
        a.fire = best.1;
        if a.fire.is_some() {
            let (id, time, hope) = best.2;
            self.seen.fired(id, o.tick, time, hope);
            return;
        }
        // Cibles fixes, seulement si l'on garde de quoi se défendre.
        let lob = matches!(f.attack, Effect::Lob { .. });
        let reach = |q: V2, r: f32| (q.dist(me.pos) < f.attack.range() + r - 0.2 && (lob || self.know.map.los(me.pos, q))).then_some(q - me.pos);
        a.fire = o.safes.iter().filter(|s| !s.mine).find_map(|s| reach(s.pos, SAFE_R));
        if a.fire.is_none() && (foes.is_empty() || me.ammo >= 2.0) {
            a.fire = o.crates.iter().filter(|c| goal.intent != Intent::Break || c.dist(goal.pos) < 1.0).find_map(|c| reach(*c, 0.4));
        }
    }

    fn super_aim(&self, o: &Observation, foes: &[Track], goal: &Goal, e: &Effect, adv: f32, boost: f32) -> Option<V2> {
        let me = &o.me;
        match *e {
            Effect::HealArea { amount, radius } => {
                let gain: f32 = o.allies.iter().filter(|a| a.pos.dist(me.pos) < radius - 0.3).map(|a| (a.max_hp - a.hp).min(amount)).sum::<f32>()
                    + (me.max_hp - me.hp).min(amount);
                let urgent = me.hp < me.max_hp * 0.35 && !foes.is_empty();
                (gain > amount * self.p.heal_area || (urgent && gain > amount * 0.6)).then_some(v2(1.0, 0.0))
            }
            Effect::Dash { damage, .. } => {
                // Ruée : achever, ou engager avec un net avantage. En repli, s'échapper.
                if goal.intent == Intent::Retreat {
                    let away = goal.pos - me.pos;
                    let close = foes.iter().any(|t| t.pos.dist(me.pos) < 4.0);
                    return (close && away.len() > 2.5 && self.know.map.los(me.pos, goal.pos)).then_some(away);
                }
                let burst = damage + self.know.fighters[me.fighter].attack.full_damage() * me.ammo.floor();
                foes.iter().filter_map(|t| self.shot(o, e, t).map(|(v, h, _)| (t, v, h)))
                    .filter(|(t, _, h)| *h >= self.p.super_min && (burst * boost * self.p.dash_burst >= t.hp || adv > self.p.dash_adv))
                    .max_by(|a, b| (b.0.hp).total_cmp(&a.0.hp))
                    .map(|(_, v, _)| v + v.norm() * 0.4)
            }
            _ => {
                let safe = (goal.intent == Intent::Siege).then(|| o.safes.iter().find(|s| !s.mine && s.pos.dist(me.pos) < e.range())).flatten();
                foes.iter().filter_map(|t| {
                    let (v, h, _) = self.shot(o, e, t)?;
                    let extra = foes.iter().filter(|u| u.id != t.id && u.pos.dist(t.pos) < 2.0).count() as f32 * 0.15;
                    Some((v, h + extra + if e.full_damage() * boost * h > t.hp { 0.15 } else { 0.0 }))
                }).filter(|x| x.1 >= self.p.super_min).max_by(|a, b| a.1.total_cmp(&b.1)).map(|x| x.0)
                    .or(safe.map(|s| s.pos - me.pos))
            }
        }
    }

    fn gadget(&self, o: &Observation, foes: &[Track], f: &Fighter, hurt: bool) -> bool {
        let me = &o.me;
        if !self.on.power || me.gadget_uses == 0 || !me.gadget_ready {
            return false;
        }
        let near = foes.iter().map(|t| t.pos.dist(me.pos)).fold(99.0, f32::min);
        match f.gadget {
            Effect::HealSelf { amount } => me.max_hp - me.hp > amount * 1.2 && (me.hp < me.max_hp * self.p.gad_heal),
            Effect::Shield { .. } => {
                let walls = self.reaching(o, f.speed);
                let v = self.prev * f.speed;
                self.incoming(o, &walls, v, v, 0.2) > me.hp * self.p.gad_shield || (near < 3.5 && me.hp < me.max_hp * 0.6)
            }
            Effect::Haste { .. } => (hurt && near < self.p.gad_flee) || (self.intent == Intent::Fight && near < 6.0 && near > f.attack.range()),
            _ => false,
        }
    }

    /// Ballon en main : tirer au but, passer, ou garder.
    fn kick(&self, o: &Observation, foes: &[Track]) -> Option<V2> {
        let map = &self.know.map;
        let me = o.me.pos;
        if o.me.ammo < 1.0 {
            return None;
        }
        let home = if o.me.team == 0 { 1.0 } else { -1.0 };
        let blocked = |to: V2| {
            let d = to - me;
            foes.iter().any(|t| {
                let r = t.pos - me;
                let along = r.dot(d.norm());
                along > 0.0 && along < d.len() && (r - d.norm() * along).len() < 1.0 + along * 0.08
            })
        };
        // Tirs au but simulés dans 72 directions, rebonds compris. On garde le plus rapide non interceptable.
        let line = if home > 0.0 { 0.0 } else { map.h as f32 };
        if (me.y - line).abs() < modes::ball::KICK_RANGE + 1.0 {
            let mut best: Option<(u32, V2)> = None;
            for i in 0..72 {
                let d = v2(1.0, 0.0).rot(i as f32 * std::f32::consts::TAU / 72.0);
                let (mut p, mut v) = (me, d * modes::ball::KICK_SPEED);
                for n in 0..45u32 {
                    modes::ball::advance(map, &mut p, &mut v);
                    if best.is_some_and(|b| b.0 <= n) || v.len() < 0.5 {
                        break;
                    }
                    let t = n as f32 * DT;
                    if foes.iter().any(|f| f.pos.dist(p) < 0.85 + (t - 0.2).max(0.0) * 1.2) {
                        break;
                    }
                    if let Some(team) = modes::ball::scored(map, p) {
                        if team == o.me.team {
                            best = Some((n, d));
                        }
                        break;
                    }
                }
            }
            if let Some((_, d)) = best {
                return Some(d);
            }
        }
        let pressed = foes.iter().any(|t| t.pos.dist(me) < 4.0);
        if pressed || o.me.hp < o.me.max_hp * 0.35 {
            let pass = o.allies.iter()
                .filter(|a| (me.y - a.pos.y) * home > -1.0 && a.pos.dist(me) < 7.0 && a.pos.dist(me) > 2.0)
                .filter(|a| map.los(me, a.pos) && !blocked(a.pos) && !foes.iter().any(|t| t.pos.dist(a.pos) < 2.5))
                .max_by(|a, b| ((me.y - a.pos.y) * home).total_cmp(&((me.y - b.pos.y) * home)));
            return pass.map(|a| a.pos - me);
        }
        None
    }
}

impl Agent for ProAgent {
    fn act(&mut self, obs: Observation) -> Action {
        let o = self.seen.update(obs, &self.know);
        self.decide(&o)
    }
    fn explain(&self) -> String {
        self.why.iter().filter(|w| w.1 > 0.0).take(3).map(|(i, s)| format!("{} {s:.1}", i.label()).replace('.', ",")).collect::<Vec<_>>().join(" · ")
    }
}

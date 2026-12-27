//! Bots de référence, volontairement simples, pour mesurer l'IA.
use crate::{Agent, Kind, Know};
use arena_sim::*;
use std::collections::VecDeque;

pub struct Bot {
    kind: Kind,
    know: Know,
    delay: usize,
    buf: VecDeque<Observation>,
    rng: Rng,
    dir: V2,
    next: u32,
    stroll: Option<V2>,
    last: Vec<(usize, V2)>,
}
impl Bot {
    pub fn new(kind: Kind, know: Know, delay: usize, seed: u64) -> Self {
        Self { kind, know, delay, buf: VecDeque::new(), rng: Rng(seed), dir: V2::default(), next: 0, stroll: None, last: vec![] }
    }
    fn walk(&self, from: V2, to: V2) -> V2 {
        follow(&self.know.map, self.know.map.dist_field(to), from, to)
    }
    /// Objectif du mode, sans finesse.
    fn objective(&self, o: &Observation) -> V2 {
        let me = o.me.pos;
        let c = self.know.map.center();
        let nearest = |v: &[V2]| v.iter().copied().min_by(|a, b| a.dist(me).total_cmp(&b.dist(me)));
        match o.mode {
            ModeKind::Showdown => {
                let d = me - c;
                if d.x.abs().max(d.y.abs()) > o.zone - 1.5 { c } else { nearest(&o.pickups).or(nearest(&o.crates)).unwrap_or(c) }
            }
            ModeKind::Gems => nearest(&o.pickups).unwrap_or(c),
            ModeKind::Ball => {
                let b = o.ball.as_ref().unwrap();
                if b.holder == Some(o.me.id) { modes::ball::own_goal(&self.know.map, 1 - o.me.team) } else { b.pos }
            }
            ModeKind::Heist => o.safes.iter().find(|s| !s.mine).map(|s| s.pos).unwrap_or(c),
            ModeKind::Knockout => c,
        }
    }
}
/// Direction qui descend le champ de distance.
pub fn follow(map: &Map, field: &[f32], from: V2, to: V2) -> V2 {
    if from.dist(to) < 1.2 && map.los(from, to) {
        return (to - from).norm();
    }
    let (x, y) = (from.x.floor() as i32, from.y.floor() as i32);
    let mut best = (f32::INFINITY, V2::default());
    for dy in -1..=1 {
        for dx in -1..=1 {
            if !map.walkable(x + dx, y + dy) || (dx != 0 && dy != 0 && !(map.walkable(x + dx, y) && map.walkable(x, y + dy))) {
                continue;
            }
            let p = v2((x + dx) as f32 + 0.5, (y + dy) as f32 + 0.5);
            let c = field[map.idx(p)] + p.dist(from) * 0.3;
            if c < best.0 {
                best = (c, p);
            }
        }
    }
    (best.1 - from).norm()
}

impl Agent for Bot {
    fn act(&mut self, now: Observation) -> Action {
        let me = now.me.clone();
        self.buf.push_back(now);
        while self.buf.len() > self.delay + 1 {
            self.buf.pop_front();
        }
        let o = self.buf[0].clone();
        if o.tick >= self.next {
            self.next = o.tick + 10 + self.rng.below(25) as u32;
            self.dir = v2(1.0, 0.0).rot(self.rng.range(0.0, std::f32::consts::TAU));
        }
        if self.kind == Kind::Random {
            let fire = self.rng.f() < 0.05;
            return Action { mv: self.dir, fire: fire.then_some(self.dir * 5.0), sup: Some(self.dir * 5.0), gadget: self.rng.f() < 0.003 };
        }
        if self.kind == Kind::Walker {
            if self.stroll.is_none_or(|p| p.dist(me.pos) < 1.0) {
                let m = &self.know.map;
                let p = v2(self.rng.below(m.w) as f32 + 0.5, self.rng.below(m.h) as f32 + 0.5);
                self.stroll = m.dist_field(m.center())[m.idx(p)].is_finite().then_some(p);
            }
            return Action { mv: self.stroll.map_or(self.dir, |p| self.walk(me.pos, p)), ..Default::default() };
        }
        let f = self.know.fighters[me.fighter].clone();
        let range = f.attack.range();
        let foe = o.enemies.iter().min_by(|a, b| a.pos.dist(me.pos).total_cmp(&b.pos.dist(me.pos)));
        let goal = self.objective(&o);
        let holding = o.ball.as_ref().is_some_and(|b| b.holder == Some(me.id));
        let mut a = Action::default();
        a.mv = self.walk(me.pos, goal);
        if holding {
            if me.pos.dist(goal) < 7.0 && self.know.map.los(me.pos, v2(goal.x, goal.y.clamp(0.5, self.know.map.h as f32 - 0.5))) {
                a.fire = Some(goal - me.pos);
            }
            return a;
        }
        if let Some(e) = foe {
            let d = e.pos - me.pos;
            let clear = matches!(f.attack, Effect::Lob { .. }) || self.know.map.los(me.pos, e.pos);
            // Vitesse lue entre deux images, pour le tacticien seulement.
            let vel = self.last.iter().find(|l| l.0 == e.id).map_or(V2::default(), |l| (e.pos - l.1) * (1.0 / DT));
            let vel = if self.kind == Kind::Tactic && vel.len() < 6.0 { vel } else { V2::default() };
            let flight = match f.attack {
                Effect::Shot { speed, .. } => d.len() / speed,
                Effect::Lob { flight, .. } => flight,
                _ => 0.0,
            } + if self.kind == Kind::Tactic { self.delay as f32 * DT } else { 0.0 };
            let d = d + vel * (flight * 0.8);
            if clear && d.len() < range {
                a.fire = Some(d);
            }
            if clear && d.len() < f.sup.range().max(3.0) {
                a.sup = Some(d);
            }
            a.gadget = d.len() < range && me.hp < me.max_hp * 0.5;
            match self.kind {
                Kind::Rusher if d.len() < 9.0 => a.mv = self.walk(me.pos, e.pos),
                Kind::Ranged if d.len() < range * 0.75 => a.mv = d.norm() * -1.0,
                Kind::Ranged if d.len() < range => a.mv = self.dir,
                Kind::Tactic if me.hp < me.max_hp * 0.35 && d.len() < 10.0 => a.mv = d.norm() * -1.0,
                Kind::Tactic if d.len() < range * 0.7 => a.mv = (d.norm() * -1.0 + self.dir * 0.8).norm(),
                Kind::Tactic if d.len() < range => a.mv = (d.norm().perp() * self.dir.x.signum() + self.dir * 0.3).norm(),
                _ => {}
            }
        }
        if self.kind == Kind::Tactic {
            // Pas de côté devant le tir le plus proche qui vient vers nous.
            let threat = o.shots.iter().filter(|s| {
                let r = me.pos - s.pos;
                let along = r.dot(s.vel.norm());
                along > 0.0 && along < s.left && (r - s.vel.norm() * along).len() < s.radius + UNIT_R + 0.3
            }).min_by(|a, b| a.pos.dist(me.pos).total_cmp(&b.pos.dist(me.pos)));
            if let Some(s) = threat {
                let side = s.vel.norm().perp();
                a.mv = side * if side.dot(me.pos - s.pos) >= 0.0 { 1.0 } else { -1.0 };
            }
            self.last = o.enemies.iter().map(|e| (e.id, e.pos)).collect();
        }
        if a.fire.is_none() {
            let near = |p: V2, r: f32| (p.dist(me.pos) < range + r - 0.3 && self.know.map.los(me.pos, p)).then_some(p - me.pos);
            a.fire = o.safes.iter().filter(|s| !s.mine).find_map(|s| near(s.pos, SAFE_R)).or(o.crates.iter().find_map(|c| near(*c, 0.5)));
        }
        a
    }
}

//! Combattants originaux et cartes. Toute donnée invalide est refusée au chargement.
use crate::geom::{v2, V2};
use serde::{Deserialize, Serialize};
use std::sync::OnceLock;

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum Effect {
    Shot { damage: f32, range: f32, speed: f32, radius: f32, count: u32, spread_deg: f32, pierce: bool },
    Lob { damage: f32, range: f32, flight: f32, radius: f32 },
    Melee { damage: f32, range: f32, arc_deg: f32 },
    Dash { damage: f32, range: f32, speed: f32, radius: f32 },
    HealArea { amount: f32, radius: f32 },
    HealSelf { amount: f32 },
    Shield { factor: f32, duration: f32 },
    Haste { factor: f32, duration: f32 },
}

impl Effect {
    /// Portée offensive (0 pour un effet non offensif).
    pub fn range(&self) -> f32 {
        match *self {
            Effect::Shot { range, .. } | Effect::Lob { range, .. } | Effect::Melee { range, .. } | Effect::Dash { range, .. } => range,
            _ => 0.0,
        }
    }
    /// Dégâts si toute l'attaque touche.
    pub fn full_damage(&self) -> f32 {
        match *self {
            Effect::Shot { damage, count, .. } => damage * count as f32,
            Effect::Lob { damage, .. } | Effect::Melee { damage, .. } | Effect::Dash { damage, .. } => damage,
            _ => 0.0,
        }
    }
    fn values(&self) -> Vec<f32> {
        match *self {
            Effect::Shot { damage, range, speed, radius, count, .. } => vec![damage, range, speed, radius, count as f32],
            Effect::Lob { damage, range, flight, radius } => vec![damage, range, flight, radius],
            Effect::Melee { damage, range, arc_deg } => vec![damage, range, arc_deg],
            Effect::Dash { damage, range, speed, radius } => vec![damage, range, speed, radius],
            Effect::HealArea { amount, radius } => vec![amount, radius],
            Effect::HealSelf { amount } => vec![amount],
            Effect::Shield { factor, duration } | Effect::Haste { factor, duration } => vec![factor, duration],
        }
    }
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Fighter {
    pub id: String,
    pub name: String,
    pub role: String,
    pub hp: f32,
    pub speed: f32,
    /// Secondes pour recharger une munition.
    pub reload: f32,
    /// Délai minimal entre deux attaques.
    pub cooldown: f32,
    /// Dégâts à infliger pour remplir le Super.
    pub super_need: f32,
    pub attack: Effect,
    #[serde(rename = "super")]
    pub sup: Effect,
    pub gadget: Effect,
    pub gadget_uses: u32,
}

pub fn parse_fighters(json: &str) -> Result<Vec<Fighter>, String> {
    let list: Vec<Fighter> = serde_json::from_str(json).map_err(|e| format!("combattants illisibles : {e}"))?;
    if list.is_empty() {
        return Err("aucun combattant".into());
    }
    for f in &list {
        let mut vals = vec![f.hp, f.speed, f.reload, f.cooldown, f.super_need];
        for e in [&f.attack, &f.sup, &f.gadget] {
            vals.extend(e.values());
        }
        if vals.iter().any(|v| !v.is_finite() || *v <= 0.0) {
            return Err(format!("combattant « {} » : toutes les valeurs doivent être positives", f.id));
        }
        if f.attack.range() <= 0.0 {
            return Err(format!("combattant « {} » : l'attaque principale doit être offensive", f.id));
        }
        if list.iter().filter(|g| g.id == f.id).count() > 1 {
            return Err(format!("combattant « {} » en double", f.id));
        }
    }
    Ok(list)
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Tile {
    Floor,
    Wall,
    Bush,
    Water,
}

#[derive(Clone, Debug)]
pub struct Map {
    pub id: String,
    pub name: String,
    pub w: usize,
    pub h: usize,
    pub solo: bool,
    pub tiles: Vec<Tile>,
    /// Points de départ : `[équipe 0, équipe 1]`, ou tout dans `[0]` en solo.
    pub spawns: [Vec<V2>; 2],
    pub crates: Vec<V2>,
    pub safes: [V2; 2],
    /// Champs de distance déjà calculés, partagés par tous les agents.
    fields: Vec<OnceLock<Vec<f32>>>,
}

#[derive(Deserialize)]
struct RawMap {
    id: String,
    name: String,
    /// `rot` : moitié haute tournée de 180°. `quad` : quart répété en miroir.
    sym: String,
    rows: Vec<String>,
}

pub fn parse_maps(json: &str) -> Result<Vec<Map>, String> {
    let raw: Vec<RawMap> = serde_json::from_str(json).map_err(|e| format!("cartes illisibles : {e}"))?;
    raw.into_iter().map(build_map).collect()
}

fn build_map(r: RawMap) -> Result<Map, String> {
    let err = |m: &str| Err(format!("carte « {} » : {m}", r.id));
    let half: Vec<Vec<char>> = r.rows.iter().map(|s| s.chars().collect()).collect();
    if half.is_empty() || half.iter().any(|l| l.len() != half[0].len() || l.is_empty()) {
        return err("lignes vides ou de largeurs différentes");
    }
    let solo = match r.sym.as_str() {
        "rot" => false,
        "quad" => true,
        _ => return err("symétrie inconnue"),
    };
    // Chaque case garde son camp d'origine : false = moitié fournie (équipe 1), true = copie (équipe 0).
    let mut full: Vec<Vec<(char, bool)>> = vec![];
    if solo {
        for row in &half {
            let mut l: Vec<_> = row.iter().map(|c| (*c, false)).collect();
            l.extend(row.iter().rev().map(|c| (*c, false)));
            full.push(l);
        }
        let mut low = full.clone();
        low.reverse();
        full.extend(low);
    } else {
        full.extend(half.iter().map(|r| r.iter().map(|c| (*c, false)).collect::<Vec<_>>()));
        // La dernière ligne fournie est l'axe : elle n'est pas dupliquée et doit être symétrique.
        let axis = &half[half.len() - 1];
        if axis.iter().ne(axis.iter().rev()) {
            return err("la ligne centrale doit être symétrique");
        }
        for row in half.iter().rev().skip(1) {
            full.push(row.iter().rev().map(|c| (*c, true)).collect());
        }
    }
    let (h, w) = (full.len(), full[0].len());
    let mut m = Map {
        id: r.id.clone(), name: r.name.clone(), w, h, solo, tiles: vec![],
        spawns: [vec![], vec![]], crates: vec![], safes: [V2::default(); 2], fields: vec![],
    };
    let mut safes = 0;
    for (y, row) in full.iter().enumerate() {
        for (x, (c, low)) in row.iter().enumerate() {
            let p = v2(x as f32 + 0.5, y as f32 + 0.5);
            let team = if solo || *low { 0 } else { 1 };
            m.tiles.push(match c {
                '#' => Tile::Wall,
                'b' => Tile::Bush,
                'w' => Tile::Water,
                '.' => Tile::Floor,
                'S' => {
                    m.spawns[team].push(p);
                    Tile::Floor
                }
                'C' => {
                    m.crates.push(p);
                    Tile::Floor
                }
                'V' => {
                    m.safes[team] = p;
                    safes += 1;
                    Tile::Floor
                }
                _ => return err(&format!("symbole inconnu « {c} »")),
            });
        }
    }
    m.fields = vec![OnceLock::new(); w * h];
    if solo && m.spawns[0].len() < 10 {
        return err("il faut au moins 10 points de départ");
    }
    if !solo && (m.spawns.iter().any(|s| s.len() != 3) || safes != 2) {
        return err("il faut 3 points de départ et un coffre par équipe");
    }
    // Tout point de départ doit être relié au centre.
    let d = m.dist_field(m.center());
    if m.spawns.iter().flatten().any(|p| !d[m.idx(*p)].is_finite()) {
        return err("un point de départ est isolé du centre");
    }
    Ok(m)
}

impl Map {
    pub fn center(&self) -> V2 {
        v2(self.w as f32 / 2.0, self.h as f32 / 2.0)
    }
    pub fn tile(&self, x: i32, y: i32) -> Tile {
        if x < 0 || y < 0 || x >= self.w as i32 || y >= self.h as i32 {
            Tile::Wall
        } else {
            self.tiles[y as usize * self.w + x as usize]
        }
    }
    pub fn at(&self, p: V2) -> Tile {
        self.tile(p.x.floor() as i32, p.y.floor() as i32)
    }
    pub fn idx(&self, p: V2) -> usize {
        let x = (p.x.max(0.0) as usize).min(self.w - 1);
        let y = (p.y.max(0.0) as usize).min(self.h - 1);
        y * self.w + x
    }
    pub fn walkable(&self, x: i32, y: i32) -> bool {
        !matches!(self.tile(x, y), Tile::Wall | Tile::Water)
    }
    /// Un corps de demi-largeur `r` tient-il à cette position ?
    pub fn fits(&self, p: V2, r: f32) -> bool {
        [(-r, -r), (r, -r), (-r, r), (r, r)]
            .iter()
            .all(|(dx, dy)| self.walkable((p.x + dx).floor() as i32, (p.y + dy).floor() as i32))
    }
    /// Distance parcourue par un tir avant un mur, au plus `max` (parcours exact de la grille).
    pub fn ray(&self, from: V2, dir: V2, max: f32) -> f32 {
        let (mut x, mut y) = (from.x.floor() as i32, from.y.floor() as i32);
        let axis = |p: f32, d: f32, c: i32| {
            if d > 0.0 {
                (1, (c as f32 + 1.0 - p) / d, 1.0 / d)
            } else if d < 0.0 {
                (-1, (c as f32 - p) / d, -1.0 / d)
            } else {
                (0, f32::INFINITY, f32::INFINITY)
            }
        };
        let (sx, mut tx, dx) = axis(from.x, dir.x, x);
        let (sy, mut ty, dy) = axis(from.y, dir.y, y);
        let mut t = 0.0;
        while t < max {
            if self.tile(x, y) == Tile::Wall {
                return t;
            }
            if sx == 0 && sy == 0 {
                break;
            }
            if tx < ty {
                x += sx;
                t = tx;
                tx += dx;
            } else {
                y += sy;
                t = ty;
                ty += dy;
            }
        }
        max
    }
    pub fn los(&self, a: V2, b: V2) -> bool {
        let d = b - a;
        let l = d.len();
        l < 1e-3 || self.ray(a, d.norm(), l) >= l - 1e-3
    }
    /// Distance de marche de chaque case jusqu'à `to` (8 directions, sans couper les coins).
    pub fn dist_field(&self, to: V2) -> &[f32] {
        self.fields[self.idx(to)].get_or_init(|| self.compute_field(to))
    }
    fn compute_field(&self, to: V2) -> Vec<f32> {
        let mut d = vec![f32::INFINITY; self.w * self.h];
        let s = self.idx(to);
        d[s] = 0.0;
        // File à seaux : coûts 5 (droit) et 7 (diagonale), en cinquièmes de case.
        let mut buckets: Vec<Vec<usize>> = vec![vec![]; 8];
        let mut cost = vec![u32::MAX; d.len()];
        cost[s] = 0;
        buckets[0].push(s);
        let (mut c, mut empty) = (0u32, 0);
        while empty < 8 {
            let list = std::mem::take(&mut buckets[(c % 8) as usize]);
            if list.is_empty() {
                empty += 1;
            } else {
                empty = 0;
            }
            for i in list {
                if cost[i] != c {
                    continue;
                }
                d[i] = c as f32 / 5.0;
                let (x, y) = ((i % self.w) as i32, (i / self.w) as i32);
                for (dx, dy) in [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)] {
                    let (nx, ny) = (x + dx, y + dy);
                    let diag = dx != 0 && dy != 0;
                    if !self.walkable(nx, ny) || (diag && !(self.walkable(nx, y) && self.walkable(x, ny))) {
                        continue;
                    }
                    let j = ny as usize * self.w + nx as usize;
                    let nc = c + if diag { 7 } else { 5 };
                    if nc < cost[j] {
                        cost[j] = nc;
                        buckets[(nc % 8) as usize].push(j);
                    }
                }
            }
            c += 1;
        }
        d
    }
}

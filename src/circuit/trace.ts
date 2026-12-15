/**
 * Tracé du circuit d'essai (inventé).
 * Construit "à la tortue" : lignes droites + virages de rayon connu.
 * La boucle est fermée automatiquement (longueur de la ligne droite de départ et
 * d'une ligne droite du retour calculées pour que le tracé se referme).
 * Aucun import Three.js : utilisable dans les tests.
 */

export interface TrackPoint {
  x: number;
  z: number;
  /** direction (unitaire) */
  dx: number;
  dz: number;
  /** distance depuis la ligne de départ (m) */
  dist: number;
  /** courbure signée (1/rayon). 0 en ligne droite */
  curvature: number;
}

type Segment =
  | { kind: 'straight'; length: number | 'A' | 'B' }
  | { kind: 'arc'; radius: number; angleDeg: number; dir: 'left' | 'right' };

/** Plan du circuit "Piste d'essai" */
const LAYOUT: Segment[] = [
  { kind: 'straight', length: 'A' }, // grande ligne droite des stands (longueur calculée)
  { kind: 'arc', radius: 210, angleDeg: 95, dir: 'right' }, // virage rapide
  { kind: 'straight', length: 350 },
  { kind: 'arc', radius: 24, angleDeg: 165, dir: 'right' }, // épingle serrée
  { kind: 'straight', length: 100 },
  { kind: 'arc', radius: 70, angleDeg: 100, dir: 'left' },
  { kind: 'straight', length: 250 },
  { kind: 'arc', radius: 85, angleDeg: 60, dir: 'right' },
  { kind: 'straight', length: 'B' }, // retour (longueur calculée)
  { kind: 'arc', radius: 95, angleDeg: 140, dir: 'right' }, // dernier virage
];

export const ROAD_HALF_WIDTH = 7.5;
export const KERB_WIDTH = 1.4;
const SAMPLE_SPACING = 2;

interface Turtle {
  x: number;
  z: number;
  heading: number; // 0 = +Z ; positif = vers la gauche (+X)
}

function runSegments(segs: Segment[], a: number, b: number, emit?: (x: number, z: number, h: number, k: number) => void): Turtle {
  const t: Turtle = { x: 0, z: 0, heading: 0 };
  for (const seg of segs) {
    if (seg.kind === 'straight') {
      const len = seg.length === 'A' ? a : seg.length === 'B' ? b : seg.length;
      const n = Math.max(1, Math.ceil(len / SAMPLE_SPACING));
      for (let i = 0; i < n; i++) {
        emit?.(t.x, t.z, t.heading, 0);
        t.x += (Math.sin(t.heading) * len) / n;
        t.z += (Math.cos(t.heading) * len) / n;
      }
    } else {
      const sign = seg.dir === 'left' ? 1 : -1;
      const total = (seg.angleDeg * Math.PI) / 180;
      const arcLen = seg.radius * total;
      const n = Math.max(2, Math.ceil(arcLen / SAMPLE_SPACING));
      const dTheta = (sign * total) / n;
      const chord = 2 * seg.radius * Math.sin(total / n / 2);
      for (let i = 0; i < n; i++) {
        emit?.(t.x, t.z, t.heading, sign / seg.radius);
        const mid = t.heading + dTheta / 2;
        t.x += Math.sin(mid) * chord;
        t.z += Math.cos(mid) * chord;
        t.heading += dTheta;
      }
    }
  }
  return t;
}

/** Calcule A et B pour que le circuit se referme (système linéaire 2x2). */
function solveClosure(): { a: number; b: number } {
  const p0 = runSegments(LAYOUT, 0, 0);
  const pa = runSegments(LAYOUT, 1, 0);
  const pb = runSegments(LAYOUT, 0, 1);
  const ax = pa.x - p0.x, az = pa.z - p0.z;
  const bx = pb.x - p0.x, bz = pb.z - p0.z;
  // a*(ax,az) + b*(bx,bz) = -(p0)
  const det = ax * bz - az * bx;
  const a = (-p0.x * bz + p0.z * bx) / det;
  const b = (-ax * p0.z + az * p0.x) / det;
  return { a, b };
}

export function buildTrackPoints(): TrackPoint[] {
  const { a, b } = solveClosure();
  if (a < 50 || b < 20) throw new Error(`Tracé impossible à refermer (A=${a.toFixed(0)}, B=${b.toFixed(0)})`);
  const pts: TrackPoint[] = [];
  let dist = 0;
  let prevX = 0, prevZ = 0;
  // on démarre la ligne de départ un peu avant la fin de la ligne droite
  runSegments(LAYOUT, a, b, (x, z, h, k) => {
    if (pts.length > 0) dist += Math.hypot(x - prevX, z - prevZ);
    pts.push({ x, z, dx: Math.sin(h), dz: Math.cos(h), dist, curvature: k });
    prevX = x;
    prevZ = z;
  });
  return pts;
}

export const TRACK_LAYOUT_INFO = solveClosure;

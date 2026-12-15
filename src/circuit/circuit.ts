/**
 * Circuit en 3D : route, vibreurs rouges et blancs, herbe, ligne de départ, décor.
 * Sert aussi à savoir sur quoi roule la voiture (route, vibreur ou herbe).
 */
import * as THREE from 'three';
import type { Surface } from '../conduite/physique-voiture';
import { buildTrackPoints, KERB_WIDTH, ROAD_HALF_WIDTH, type TrackPoint } from './trace';

export interface SurfaceInfo {
  surface: Surface;
  /** indice du point de piste le plus proche */
  index: number;
  /** distance au centre de la piste (m) */
  lateral: number;
}

/** au-delà, la voiture est repoussée (limite du terrain) */
export const BOUNDARY_DISTANCE = 55;

/** Génère une texture dessinée par code (pas de fichier à télécharger : marche hors connexion). */
function canvasTexture(size: number, draw: (ctx: CanvasRenderingContext2D, s: number) => void): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const ctx = c.getContext('2d')!;
  draw(ctx, size);
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

/** petit générateur pseudo-aléatoire : le décor est toujours le même */
function rng(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

export class Track {
  readonly points: TrackPoint[];
  readonly group = new THREE.Group();
  readonly length: number;
  private kerbAt: Uint8Array;

  constructor() {
    this.points = buildTrackPoints();
    const last = this.points[this.points.length - 1];
    this.length = last.dist + Math.hypot(this.points[0].x - last.x, this.points[0].z - last.z);
    this.kerbAt = this.computeKerbs();

    this.buildGround();
    this.buildRoad();
    this.buildKerbs();
    this.buildStartLine();
    this.buildDecor();
  }

  /** Position de départ : sur la grande ligne droite. */
  startPose(): { x: number; z: number; yaw: number; index: number } {
    return this.poseAt(12);
  }

  /** Position sur la piste à un indice donné (pour "Remettre sur la piste"). */
  poseAt(index: number): { x: number; z: number; yaw: number; index: number } {
    const n = this.points.length;
    const i = ((index % n) + n) % n;
    const p = this.points[i];
    return { x: p.x, z: p.z, yaw: Math.atan2(p.dx, p.dz), index: i };
  }

  /** Quelle surface sous la voiture ? Recherche locale autour du dernier point connu (rapide). */
  query(x: number, z: number, hint: number): SurfaceInfo {
    const pts = this.points;
    const n = pts.length;
    let best = -1;
    let bestD = Infinity;
    const scan = (from: number, to: number, stepI: number) => {
      for (let k = from; k <= to; k += stepI) {
        const i = ((k % n) + n) % n;
        const p = pts[i];
        const d = (p.x - x) * (p.x - x) + (p.z - z) * (p.z - z);
        if (d < bestD) {
          bestD = d;
          best = i;
        }
      }
    };
    if (hint >= 0) scan(hint - 30, hint + 30, 1);
    // si on est loin (ou pas de point connu), recherche complète
    if (hint < 0 || bestD > 40 * 40) {
      scan(0, n - 1, 3);
      scan(best - 4, best + 4, 1);
    }
    // distance latérale exacte : projection sur le segment
    const p = pts[best];
    const lateral = Math.abs((x - p.x) * p.dz - (z - p.z) * p.dx);
    let surface: Surface = 'road';
    if (lateral > ROAD_HALF_WIDTH + KERB_WIDTH) surface = 'grass';
    else if (lateral > ROAD_HALF_WIDTH) surface = this.kerbAt[best] ? 'kerb' : 'grass';
    return { surface, index: best, lateral };
  }

  /** Côté gauche (+1) ou droit (-1) de la piste */
  sideOf(x: number, z: number, index: number): number {
    const p = this.points[index];
    return (x - p.x) * p.dz - (z - p.z) * p.dx >= 0 ? 1 : -1;
  }

  // ------------------------------------------------------------------------------------------

  private computeKerbs(): Uint8Array {
    const n = this.points.length;
    const k = new Uint8Array(n);
    // vibreurs dans les virages, prolongés un peu avant et après
    for (let i = 0; i < n; i++) {
      if (Math.abs(this.points[i].curvature) > 1 / 260) {
        for (let j = -8; j <= 8; j++) k[(i + j + n) % n] = 1;
      }
    }
    return k;
  }

  private buildGround(): void {
    const grassTex = canvasTexture(256, (ctx, s) => {
      ctx.fillStyle = '#4f8a32';
      ctx.fillRect(0, 0, s, s);
      // bandes de tonte
      ctx.fillStyle = 'rgba(255,255,255,0.05)';
      ctx.fillRect(0, 0, s, s / 2);
      const r = rng(7);
      for (let i = 0; i < 5000; i++) {
        const g = 100 + Math.floor(r() * 70);
        ctx.fillStyle = `rgba(${Math.floor(g * 0.45)},${g},${Math.floor(g * 0.3)},0.5)`;
        ctx.fillRect(r() * s, r() * s, 1.5, 1.5);
      }
    });
    grassTex.repeat.set(220, 220);
    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(5000, 5000),
      new THREE.MeshLambertMaterial({ map: grassTex }),
    );
    ground.rotation.x = -Math.PI / 2;
    ground.position.set(-300, 0, 380);
    ground.receiveShadow = true;
    this.group.add(ground);
  }

  /** ruban le long de la piste, entre deux décalages latéraux */
  private ribbon(inner: number, outer: number, y: number, uvScaleV: number, filter?: (i: number) => boolean): THREE.BufferGeometry {
    const pts = this.points;
    const n = pts.length;
    const pos: number[] = [];
    const uv: number[] = [];
    const idx: number[] = [];
    let vi = 0;
    for (let i = 0; i <= n; i++) {
      const p = pts[i % n];
      const lx = p.dz, lz = -p.dx; // vecteur "gauche"
      const v = (i === n ? this.length : p.dist) / uvScaleV;
      pos.push(p.x + lx * inner, y, p.z + lz * inner, p.x + lx * outer, y, p.z + lz * outer);
      uv.push(0, v, 1, v);
      if (i < n && (!filter || filter(i))) idx.push(vi, vi + 2, vi + 1, vi + 1, vi + 2, vi + 3);
      vi += 2;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    g.setIndex(idx);
    g.computeVertexNormals();
    return g;
  }

  private buildRoad(): void {
    const roadTex = canvasTexture(256, (ctx, s) => {
      ctx.fillStyle = '#4a4c50';
      ctx.fillRect(0, 0, s, s);
      const r = rng(3);
      for (let i = 0; i < 9000; i++) {
        const g = 55 + Math.floor(r() * 60);
        ctx.fillStyle = `rgba(${g},${g},${g + 4},0.6)`;
        ctx.fillRect(r() * s, r() * s, 1.3, 1.3);
      }
      // traces de pneus au milieu
      ctx.fillStyle = 'rgba(20,20,22,0.12)';
      ctx.fillRect(s * 0.3, 0, s * 0.12, s);
      ctx.fillRect(s * 0.58, 0, s * 0.12, s);
      // lignes blanches de bord
      ctx.fillStyle = '#eeeeea';
      ctx.fillRect(s * 0.015, 0, s * 0.025, s);
      ctx.fillRect(s * 0.96, 0, s * 0.025, s);
    });
    const mat = new THREE.MeshLambertMaterial({ map: roadTex });
    // l'intérieur et l'extérieur de la route : le ruban va de -W (droite) à +W (gauche)
    const road = new THREE.Mesh(this.ribbon(-ROAD_HALF_WIDTH, ROAD_HALF_WIDTH, 0.03, 16), mat);
    road.receiveShadow = true;
    this.group.add(road);

    // bas-côté sable/gravier clair au bord de la route (fine bande)
    const shoulderMat = new THREE.MeshLambertMaterial({ color: 0x8f8a78 });
    const shoulderL = new THREE.Mesh(
      this.ribbon(ROAD_HALF_WIDTH, ROAD_HALF_WIDTH + 2.4, 0.015, 10, (i) => !this.kerbAt[i]),
      shoulderMat,
    );
    const shoulderR = new THREE.Mesh(
      this.ribbon(-ROAD_HALF_WIDTH - 2.4, -ROAD_HALF_WIDTH, 0.015, 10, (i) => !this.kerbAt[i]),
      shoulderMat,
    );
    shoulderL.receiveShadow = shoulderR.receiveShadow = true;
    this.group.add(shoulderL, shoulderR);
  }

  private buildKerbs(): void {
    const pts = this.points;
    const n = pts.length;
    const pos: number[] = [];
    const col: number[] = [];
    const red = new THREE.Color(0xd42a22);
    const white = new THREE.Color(0xf2f2ee);
    const pushQuad = (i: number, inner: number, outer: number, c: THREE.Color, hIn: number, hOut: number) => {
      const a = pts[i], b = pts[(i + 1) % n];
      const ax = a.dz, az = -a.dx, bx = b.dz, bz = -b.dx;
      const v = [
        [a.x + ax * inner, hIn, a.z + az * inner],
        [a.x + ax * outer, hOut, a.z + az * outer],
        [b.x + bx * inner, hIn, b.z + bz * inner],
        [b.x + bx * outer, hOut, b.z + bz * outer],
      ];
      // deux triangles, orientés vers le haut
      const order = inner < outer ? [0, 2, 1, 1, 2, 3] : [0, 1, 2, 1, 3, 2];
      for (const k of order) {
        pos.push(...v[k]);
        col.push(c.r, c.g, c.b);
      }
    };
    for (let i = 0; i < n; i++) {
      if (!this.kerbAt[i]) continue;
      const c = i % 2 === 0 ? red : white;
      pushQuad(i, ROAD_HALF_WIDTH, ROAD_HALF_WIDTH + KERB_WIDTH, c, 0.07, 0.035);
      pushQuad(i, -ROAD_HALF_WIDTH, -ROAD_HALF_WIDTH - KERB_WIDTH, c, 0.07, 0.035);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    g.computeVertexNormals();
    const kerbs = new THREE.Mesh(g, new THREE.MeshLambertMaterial({ vertexColors: true }));
    kerbs.receiveShadow = true;
    this.group.add(kerbs);
  }

  private buildStartLine(): void {
    const tex = canvasTexture(128, (ctx, s) => {
      const cells = 8;
      const c = s / cells;
      for (let y = 0; y < cells; y++)
        for (let x = 0; x < cells; x++) {
          ctx.fillStyle = (x + y) % 2 ? '#111' : '#f4f4f4';
          ctx.fillRect(x * c, y * c, c, c);
        }
    });
    tex.repeat.set(ROAD_HALF_WIDTH * 2 / 2, 1);
    const p = this.points[0];
    const line = new THREE.Mesh(
      new THREE.PlaneGeometry(ROAD_HALF_WIDTH * 2, 2),
      new THREE.MeshLambertMaterial({ map: tex }),
    );
    line.rotation.x = -Math.PI / 2;
    line.rotation.z = Math.atan2(p.dx, p.dz);
    line.position.set(p.x, 0.04, p.z);
    line.receiveShadow = true;
    this.group.add(line);

    // portique au-dessus de la ligne
    const yaw = Math.atan2(p.dx, p.dz);
    const gantry = new THREE.Group();
    const postMat = new THREE.MeshLambertMaterial({ color: 0x2b2f36 });
    const beamMat = new THREE.MeshLambertMaterial({ color: 0xff6a13 });
    for (const side of [-1, 1]) {
      const post = new THREE.Mesh(new THREE.BoxGeometry(0.5, 7, 0.5), postMat);
      post.position.set(side * (ROAD_HALF_WIDTH + 2.5), 3.5, 0);
      gantry.add(post);
    }
    const beam = new THREE.Mesh(new THREE.BoxGeometry(ROAD_HALF_WIDTH * 2 + 5.5, 1.4, 0.6), beamMat);
    beam.position.y = 7.2;
    gantry.add(beam);
    const stripe = new THREE.Mesh(
      new THREE.BoxGeometry(ROAD_HALF_WIDTH * 2 + 5.6, 0.3, 0.62),
      new THREE.MeshLambertMaterial({ color: 0xffffff }),
    );
    stripe.position.y = 7.2;
    gantry.add(stripe);
    gantry.position.set(p.x, 0, p.z);
    gantry.rotation.y = yaw;
    this.group.add(gantry);
  }

  private distanceToTrack(x: number, z: number): number {
    let best = Infinity;
    const pts = this.points;
    for (let i = 0; i < pts.length; i += 3) {
      const d = (pts[i].x - x) ** 2 + (pts[i].z - z) ** 2;
      if (d < best) best = d;
    }
    return Math.sqrt(best);
  }

  private buildDecor(): void {
    const r = rng(42);

    // ---------- tribune le long de la ligne droite (côté extérieur = gauche) ----------
    const stand = new THREE.Group();
    const steps = 6;
    const standLen = 120;
    const concrete = new THREE.MeshLambertMaterial({ color: 0xb9bcc2 });
    const seatColors = [0x1f6fd1, 0xe9e9e9, 0x1f6fd1, 0xe9e9e9, 0x1f6fd1, 0xe9e9e9];
    for (let s = 0; s < steps; s++) {
      const step = new THREE.Mesh(new THREE.BoxGeometry(1.6, 0.8 + s * 0.8, standLen), concrete);
      step.position.set(s * 1.6, (0.8 + s * 0.8) / 2, 0);
      stand.add(step);
      const seats = new THREE.Mesh(
        new THREE.BoxGeometry(1.2, 0.25, standLen - 2),
        new THREE.MeshLambertMaterial({ color: seatColors[s] }),
      );
      seats.position.set(s * 1.6, 0.8 + s * 0.8 + 0.12, 0);
      stand.add(seats);
    }
    const roof = new THREE.Mesh(
      new THREE.BoxGeometry(11, 0.4, standLen + 4),
      new THREE.MeshLambertMaterial({ color: 0xf1f1f1 }),
    );
    roof.position.set(4, 8.6, 0);
    stand.add(roof);
    for (let k = -2; k <= 2; k++) {
      const pillar = new THREE.Mesh(new THREE.BoxGeometry(0.4, 8.6, 0.4), concrete);
      pillar.position.set(9.4, 4.3, k * (standLen / 4.2));
      stand.add(pillar);
    }
    stand.position.set(ROAD_HALF_WIDTH + 18, 0, 160);
    this.group.add(stand);

    // muret le long de la ligne droite, devant la tribune
    const wall = new THREE.Mesh(
      new THREE.BoxGeometry(0.4, 1.1, 420),
      new THREE.MeshLambertMaterial({ color: 0xdfe3e8 }),
    );
    wall.position.set(ROAD_HALF_WIDTH + 11, 0.55, 200);
    this.group.add(wall);
    const wallStripe = new THREE.Mesh(
      new THREE.BoxGeometry(0.42, 0.25, 420),
      new THREE.MeshLambertMaterial({ color: 0xff6a13 }),
    );
    wallStripe.position.set(ROAD_HALF_WIDTH + 11, 0.9, 200);
    this.group.add(wallStripe);

    // ---------- arbres (instanciés : un seul appel de dessin pour tous) ----------
    const treePositions: { x: number; z: number; s: number }[] = [];
    let tries = 0;
    while (treePositions.length < 420 && tries < 8000) {
      tries++;
      const x = -900 + r() * 1200;
      const z = -350 + r() * 1450;
      const d = this.distanceToTrack(x, z);
      if (d < BOUNDARY_DISTANCE + 6 || d > 260) continue;
      if (x > ROAD_HALF_WIDTH + 5 && x < 60 && z > 60 && z < 280) continue; // derrière la tribune
      treePositions.push({ x, z, s: 0.8 + r() * 0.7 });
    }
    const trunkGeo = new THREE.CylinderGeometry(0.25, 0.35, 2.4, 6);
    trunkGeo.translate(0, 1.2, 0);
    const leafGeo = new THREE.ConeGeometry(2.2, 6.5, 7);
    leafGeo.translate(0, 5.2, 0);
    const trunks = new THREE.InstancedMesh(trunkGeo, new THREE.MeshLambertMaterial({ color: 0x5a3d26 }), treePositions.length);
    const leaves = new THREE.InstancedMesh(leafGeo, new THREE.MeshLambertMaterial({ color: 0xffffff }), treePositions.length);
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const col = new THREE.Color();
    treePositions.forEach((t, i) => {
      q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), r() * Math.PI * 2);
      m.compose(new THREE.Vector3(t.x, 0, t.z), q, new THREE.Vector3(t.s, t.s, t.s));
      trunks.setMatrixAt(i, m);
      leaves.setMatrixAt(i, m);
      col.setHSL(0.25 + r() * 0.08, 0.45 + r() * 0.2, 0.2 + r() * 0.1);
      leaves.setColorAt(i, col);
    });
    this.group.add(trunks, leaves);

    // ---------- collines à l'horizon ----------
    const hillGeo = new THREE.CylinderGeometry(1900, 1900, 1, 96, 1, true);
    const hp = hillGeo.attributes.position as THREE.BufferAttribute;
    for (let i = 0; i < hp.count; i++) {
      if (hp.getY(i) > 0) {
        const a = Math.atan2(hp.getZ(i), hp.getX(i));
        const h = 90 + Math.sin(a * 3) * 60 + Math.sin(a * 7 + 1) * 35 + Math.sin(a * 13 + 2) * 15;
        hp.setY(i, h);
      } else hp.setY(i, -5);
    }
    hillGeo.computeVertexNormals();
    const hills = new THREE.Mesh(
      hillGeo,
      new THREE.MeshLambertMaterial({ color: 0x5f8f5a, side: THREE.BackSide, fog: true }),
    );
    hills.position.set(-300, 0, 380);
    this.group.add(hills);
  }
}

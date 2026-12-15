/**
 * Voiture GT inventée, construite en code (aucun modèle existant).
 * Carrosserie, vitres, aileron, feux, roues qui tournent et braquent.
 * L'avant de la voiture regarde vers +Z.
 */
import * as THREE from 'three';

export interface CarVisual {
  root: THREE.Group;
  /** à appeler à chaque image */
  update(steerAngle: number, spinFront: number, spinRear: number, braking: boolean, bodyRoll: number, bodyPitch: number): void;
}

const BODY_COLOR = 0xff5a1f; // orange "Jeu GT"
const ACCENT_COLOR = 0x15171c;

/** profil latéral → volume arrondi (extrusion sur la largeur) */
function extrudeProfile(points: [number, number][], width: number, bevel: number): THREE.ExtrudeGeometry {
  const shape = new THREE.Shape();
  shape.moveTo(points[0][0], points[0][1]);
  for (let i = 1; i < points.length; i++) shape.lineTo(points[i][0], points[i][1]);
  shape.closePath();
  const g = new THREE.ExtrudeGeometry(shape, {
    depth: width - bevel * 2,
    bevelEnabled: true,
    bevelThickness: bevel,
    bevelSize: bevel * 0.8,
    bevelSegments: 3,
    curveSegments: 4,
  });
  // forme dessinée en (z, y) ; extrusion sur x, centrée
  g.rotateY(-Math.PI / 2);
  g.translate((width - bevel * 2) / 2, 0, 0);
  g.computeVertexNormals();
  return g;
}

function smoothProfile(points: [number, number][], segments = 6): [number, number][] {
  // lisse les angles avec une courbe passant par les points
  const curve = new THREE.SplineCurve(points.map(([x, y]) => new THREE.Vector2(x, y)));
  return curve.getPoints(points.length * segments).map((p) => [p.x, p.y] as [number, number]);
}

function makeWheel(tyreMat: THREE.Material, rimMat: THREE.Material, discMat: THREE.Material, side: number): { pivot: THREE.Group; spin: THREE.Group } {
  const pivot = new THREE.Group(); // braquage
  const spin = new THREE.Group(); // rotation de la roue
  pivot.add(spin);

  const radius = 0.34;
  const width = 0.29;
  const tyre = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, width, 22, 1), tyreMat);
  tyre.rotation.z = Math.PI / 2;
  spin.add(tyre);

  // jante : disque + 5 branches (visibles côté extérieur)
  const rimFace = new THREE.Mesh(new THREE.CylinderGeometry(0.235, 0.235, 0.02, 20), discMat);
  rimFace.rotation.z = Math.PI / 2;
  rimFace.position.x = side * (width / 2 - 0.02);
  spin.add(rimFace);
  const lip = new THREE.Mesh(new THREE.TorusGeometry(0.235, 0.022, 6, 22), rimMat);
  lip.rotation.y = Math.PI / 2;
  lip.position.x = side * (width / 2 + 0.002);
  spin.add(lip);
  for (let k = 0; k < 5; k++) {
    const spoke = new THREE.Mesh(new THREE.BoxGeometry(0.035, 0.42, 0.06), rimMat);
    spoke.position.x = side * (width / 2 + 0.005);
    spoke.rotation.x = (k / 5) * Math.PI * 2;
    spin.add(spoke);
  }
  const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.04, 10), rimMat);
  hub.rotation.z = Math.PI / 2;
  hub.position.x = side * (width / 2 + 0.01);
  spin.add(hub);
  return { pivot, spin };
}

export function createCar(): CarVisual {
  const root = new THREE.Group();
  const body = new THREE.Group(); // la caisse (penche en virage)
  root.add(body);

  const paint = new THREE.MeshStandardMaterial({ color: BODY_COLOR, metalness: 0.45, roughness: 0.32 });
  const dark = new THREE.MeshStandardMaterial({ color: ACCENT_COLOR, metalness: 0.3, roughness: 0.6 });
  const glass = new THREE.MeshStandardMaterial({ color: 0x1a2532, metalness: 0.6, roughness: 0.08 });
  const tyreMat = new THREE.MeshStandardMaterial({ color: 0x1b1b1d, roughness: 0.9 });
  const rimMat = new THREE.MeshStandardMaterial({ color: 0xc9ccd2, metalness: 0.85, roughness: 0.25 });
  const discMat = new THREE.MeshStandardMaterial({ color: 0x2a2c30, metalness: 0.5, roughness: 0.5 });
  const headMat = new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0xfff4d6, emissiveIntensity: 1.2 });
  const tailMat = new THREE.MeshStandardMaterial({ color: 0x550000, emissive: 0xff1a1a, emissiveIntensity: 0.6 });

  // ---------- carrosserie (profil latéral inventé : long capot, cabine reculée) ----------
  const bodyProfile = smoothProfile([
    [-2.28, 0.3],
    [-2.32, 0.62],
    [-2.2, 0.92],
    [-1.3, 0.98],
    [0.6, 0.86],
    [1.7, 0.72],
    [2.28, 0.52],
    [2.33, 0.3],
    [2.2, 0.2],
    [-2.18, 0.2],
  ], 5);
  const bodyMesh = new THREE.Mesh(extrudeProfile(bodyProfile, 1.94, 0.12), paint);
  bodyMesh.castShadow = true;
  body.add(bodyMesh);

  // ---------- cabine vitrée ----------
  const cabinProfile = smoothProfile([
    [-1.55, 0.93],
    [-0.95, 1.22],
    [-0.15, 1.27],
    [0.75, 0.9],
  ], 6);
  const cabin = new THREE.Mesh(extrudeProfile(cabinProfile, 1.5, 0.1), glass);
  cabin.castShadow = true;
  body.add(cabin);
  // toit couleur carrosserie
  const roof = new THREE.Mesh(new THREE.BoxGeometry(1.32, 0.05, 0.82), paint);
  roof.position.set(0, 1.285, -0.55);
  body.add(roof);
  // bande décorative centrale (livrée inventée)
  const stripeMat = new THREE.MeshStandardMaterial({ color: 0xffffff, metalness: 0.2, roughness: 0.4 });
  const stripe = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.055, 0.84), stripeMat);
  stripe.position.set(0, 1.293, -0.55);
  body.add(stripe);
  const hoodStripe = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.02, 1.45), stripeMat);
  hoodStripe.position.set(0, 0.885, 1.4);
  hoodStripe.rotation.x = 0.15;
  body.add(hoodStripe);

  // bas de caisse, diffuseur, lame avant
  const skirt = new THREE.Mesh(new THREE.BoxGeometry(2.0, 0.12, 3.0), dark);
  skirt.position.set(0, 0.24, 0);
  body.add(skirt);
  const splitter = new THREE.Mesh(new THREE.BoxGeometry(1.9, 0.05, 0.3), dark);
  splitter.position.set(0, 0.2, 2.25);
  body.add(splitter);
  const diffuser = new THREE.Mesh(new THREE.BoxGeometry(1.7, 0.2, 0.25), dark);
  diffuser.position.set(0, 0.28, -2.28);
  body.add(diffuser);
  // grille avant
  const grille = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.14, 0.05), dark);
  grille.position.set(0, 0.36, 2.33);
  body.add(grille);

  // ---------- aileron ----------
  const wing = new THREE.Mesh(new THREE.BoxGeometry(1.86, 0.05, 0.36), dark);
  wing.position.set(0, 1.28, -2.0);
  wing.rotation.x = -0.1;
  wing.castShadow = true;
  body.add(wing);
  for (const s of [-1, 1]) {
    const stand = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.34, 0.2), dark);
    stand.position.set(s * 0.6, 1.1, -2.0);
    body.add(stand);
    const plate = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.22, 0.44), paint);
    plate.position.set(s * 0.94, 1.3, -2.0);
    body.add(plate);
  }

  // ---------- feux ----------
  for (const s of [-1, 1]) {
    const head = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.07, 0.12), headMat);
    head.position.set(s * 0.68, 0.57, 2.22);
    head.rotation.y = s * 0.25;
    head.rotation.x = -0.35;
    body.add(head);
    const tail = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.08, 0.06), tailMat);
    tail.position.set(s * 0.6, 0.84, -2.32);
    body.add(tail);
    // rétroviseurs
    const mirror = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.1, 0.14), paint);
    mirror.position.set(s * 0.88, 1.0, 0.55);
    body.add(mirror);
  }
  // bandeau arrière lumineux
  const tailBar = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.025, 0.05), tailMat);
  tailBar.position.set(0, 0.84, -2.33);
  body.add(tailBar);

  // ---------- roues ----------
  const trackHalf = 0.86;
  const front = 1.38;
  const rear = -1.36;
  const wheels = {
    fl: makeWheel(tyreMat, rimMat, discMat, 1),
    fr: makeWheel(tyreMat, rimMat, discMat, -1),
    rl: makeWheel(tyreMat, rimMat, discMat, 1),
    rr: makeWheel(tyreMat, rimMat, discMat, -1),
  };
  wheels.fl.pivot.position.set(trackHalf, 0.34, front);
  wheels.fr.pivot.position.set(-trackHalf, 0.34, front);
  wheels.rl.pivot.position.set(trackHalf + 0.02, 0.34, rear);
  wheels.rr.pivot.position.set(-trackHalf - 0.02, 0.34, rear);
  for (const w of Object.values(wheels)) {
    w.spin.traverse((o) => {
      if ((o as THREE.Mesh).isMesh) o.castShadow = true;
    });
    root.add(w.pivot);
  }
  // passages de roue sombres (donnent du relief)
  for (const [x, z] of [[1, front], [-1, front], [1, rear], [-1, rear]] as const) {
    const arch = new THREE.Mesh(new THREE.CylinderGeometry(0.4, 0.4, 0.06, 18, 1, false, 0, Math.PI), dark);
    arch.rotation.z = Math.PI / 2; // demi-disque sur le dessus de la roue
    arch.position.set(x * 0.975, 0.36, z);
    body.add(arch);
  }

  return {
    root,
    update(steerAngle, spinFront, spinRear, braking, bodyRoll, bodyPitch) {
      wheels.fl.pivot.rotation.y = steerAngle;
      wheels.fr.pivot.rotation.y = steerAngle;
      wheels.fl.spin.rotation.x = spinFront;
      wheels.fr.spin.rotation.x = spinFront;
      wheels.rl.spin.rotation.x = spinRear;
      wheels.rr.spin.rotation.x = spinRear;
      tailMat.emissiveIntensity = braking ? 2.2 : 0.6;
      body.rotation.z = bodyRoll;
      body.rotation.x = bodyPitch;
    },
  };
}

/** ombre douce sous la voiture (toujours présente, très peu coûteuse) */
export function createBlobShadow(): THREE.Mesh {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const ctx = c.getContext('2d')!;
  const g = ctx.createRadialGradient(32, 32, 4, 32, 32, 32);
  g.addColorStop(0, 'rgba(0,0,0,0.55)');
  g.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 64, 64);
  const tex = new THREE.CanvasTexture(c);
  const m = new THREE.Mesh(
    new THREE.PlaneGeometry(2.6, 5.4),
    new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false }),
  );
  m.rotation.x = -Math.PI / 2;
  m.position.y = 0.05;
  return m;
}

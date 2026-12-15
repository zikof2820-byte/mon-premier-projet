/**
 * Physique de la voiture — entre arcade et simulation.
 *
 * Modèle "bicyclette" : un essieu avant (qui braque) et un essieu arrière (propulsion).
 * Calculé à pas fixe (PHYSICS_STEP) : le résultat est le même sur tous les téléphones.
 * Aucun import de Three.js ici : ce fichier peut être testé tout seul.
 *
 * Repère : X et Z au sol, Y vers le haut. Cap (yaw) = 0 => la voiture regarde vers +Z.
 * Cap positif => la voiture tourne vers la gauche.
 */

export const PHYSICS_STEP = 1 / 120;

export type Surface = 'road' | 'kerb' | 'grass';

export interface DriveInput {
  /** -1 (gauche) … +1 (droite) */
  steer: number;
  /** 0 … 1 */
  throttle: number;
  /** 0 … 1 */
  brake: number;
  handbrake: boolean;
}

export interface CarSpec {
  mass: number;
  inertia: number;
  cgToFront: number;
  cgToRear: number;
  cgHeight: number;
  wheelRadius: number;
  gears: number[];
  reverseGear: number;
  finalDrive: number;
  idleRpm: number;
  redlineRpm: number;
  upshiftRpm: number;
  downshiftRpm: number;
  shiftTime: number;
  dragCoef: number;
  rollingCoef: number;
  downforceCoef: number;
  maxBrakeForce: number;
  brakeBiasFront: number;
  maxSteerLow: number;
  maxSteerHigh: number;
  gripRoad: number;
  gripKerb: number;
  gripGrass: number;
}

export const GT_SPEC: CarSpec = {
  mass: 1350,
  inertia: 1900,
  cgToFront: 1.22,
  cgToRear: 1.38,
  cgHeight: 0.45,
  wheelRadius: 0.34,
  gears: [3.05, 2.15, 1.68, 1.37, 1.15, 0.99],
  reverseGear: 3.2,
  finalDrive: 3.4,
  idleRpm: 950,
  redlineRpm: 7800,
  upshiftRpm: 7300,
  downshiftRpm: 3600,
  shiftTime: 0.16,
  dragCoef: 0.47,
  rollingCoef: 12,
  downforceCoef: 0.9,
  maxBrakeForce: 19500,
  brakeBiasFront: 0.62,
  maxSteerLow: 0.6,
  maxSteerHigh: 0.07,
  gripRoad: 1.18,
  gripKerb: 1.05,
  gripGrass: 0.55,
};

const G = 9.81;
const RPM_TO_RADS = (2 * Math.PI) / 60;

/** Couple moteur (N·m) selon le régime. Courbe inventée, pleine en milieu de régime. */
function engineTorque(rpm: number): number {
  const r = Math.max(800, Math.min(rpm, 8000));
  if (r < 2000) return 300 + (r - 800) * (130 / 1200); // 300 → 430
  if (r < 5200) return 430 + (r - 2000) * (60 / 3200); // 430 → 490
  if (r < 7000) return 490 - (r - 5200) * (60 / 1800); // 490 → 430
  return 430 - (r - 7000) * (130 / 1000); // chute après 7000
}

/** Force latérale d'un pneu normalisée (0…1) selon l'angle de dérive. Pic vers 7°, puis baisse = glissade. */
function tyreCurve(slipAngle: number): number {
  return Math.sin(1.45 * Math.atan(15 * slipAngle));
}

function clamp(v: number, a: number, b: number): number {
  return v < a ? a : v > b ? b : v;
}

export class CarPhysics {
  readonly spec: CarSpec;

  // --- état (monde) ---
  x = 0;
  z = 0;
  yaw = 0;
  vx = 0;
  vz = 0;
  yawRate = 0;

  // --- état interne ---
  steerAngle = 0;
  gear = 1; // 1..6, -1 = marche arrière, 0 = point mort
  rpm = 950;
  shiftTimer = 0;
  surface: Surface = 'road';
  /** pour le rendu : rotation des roues (rad) */
  wheelSpinFront = 0;
  wheelSpinRear = 0;
  /** 0…1 : intensité de la glissade (pour effets) */
  slideAmount = 0;
  rearSlipAngle = 0;

  private longAccel = 0;
  private wantReverseTimer = 0;

  constructor(spec: CarSpec = GT_SPEC) {
    this.spec = spec;
    this.rpm = spec.idleRpm;
  }

  get wheelBase(): number {
    return this.spec.cgToFront + this.spec.cgToRear;
  }

  /** vitesse vers l'avant (m/s), négative en marche arrière */
  get forwardSpeed(): number {
    return this.vx * Math.sin(this.yaw) + this.vz * Math.cos(this.yaw);
  }

  get speedKmh(): number {
    return Math.hypot(this.vx, this.vz) * 3.6;
  }

  /** Place la voiture à l'arrêt, à un endroit précis. */
  reset(x: number, z: number, yaw: number): void {
    this.x = x;
    this.z = z;
    this.yaw = yaw;
    this.vx = this.vz = this.yawRate = 0;
    this.steerAngle = 0;
    this.gear = 1;
    this.rpm = this.spec.idleRpm;
    this.shiftTimer = 0;
    this.longAccel = 0;
    this.slideAmount = 0;
    this.wantReverseTimer = 0;
  }

  /** Avance la simulation d'un pas fixe. */
  step(input: DriveInput, dt: number = PHYSICS_STEP): void {
    const s = this.spec;
    const sinY = Math.sin(this.yaw);
    const cosY = Math.cos(this.yaw);

    // Vitesse dans le repère de la voiture
    const vLong = this.vx * sinY + this.vz * cosY; // vers l'avant
    const vLat = this.vx * cosY - this.vz * sinY; // vers la gauche
    const speed = Math.abs(vLong);

    // ---------- Direction : réponse immédiate, moins d'angle à haute vitesse ----------
    const maxSteer = Math.max(s.maxSteerHigh, s.maxSteerLow / (1 + speed / 9));
    const targetSteer = -clamp(input.steer, -1, 1) * maxSteer; // droite = angle négatif
    const steerRate = 7.5; // rad/s : rapide = réactif
    const dSteer = targetSteer - this.steerAngle;
    this.steerAngle += clamp(dSteer, -steerRate * dt, steerRate * dt);
    const delta = this.steerAngle;

    // ---------- Surface ----------
    const grip =
      this.surface === 'grass' ? s.gripGrass : this.surface === 'kerb' ? s.gripKerb : s.gripRoad;

    // ---------- Boîte automatique (+ marche arrière) ----------
    let throttle = clamp(input.throttle, 0, 1);
    let brake = clamp(input.brake, 0, 1);
    this.updateGearbox(vLong, throttle, brake, dt);
    if (this.gear === -1) {
      // en marche arrière, la pédale de frein sert d'accélérateur (et inversement)
      const t = throttle;
      throttle = brake;
      brake = t;
    }

    // ---------- Moteur ----------
    const gearRatio =
      this.gear > 0 ? s.gears[this.gear - 1] : this.gear === -1 ? s.reverseGear : 0;
    const wheelRads = vLong / s.wheelRadius;
    const coupledRpm = Math.abs(wheelRads * gearRatio * s.finalDrive) / RPM_TO_RADS;
    const shifting = this.shiftTimer > 0;

    let driveForce = 0;
    if (gearRatio > 0 && !shifting) {
      const engRpm = Math.max(coupledRpm, s.idleRpm);
      let torque = engineTorque(engRpm) * throttle;
      if (engRpm >= s.redlineRpm) torque = 0; // rupteur
      driveForce = (torque * gearRatio * s.finalDrive * 0.88) / s.wheelRadius;
      if (this.gear === -1) driveForce = -Math.min(driveForce, 5000);
      // frein moteur quand on lâche l'accélérateur
      if (throttle < 0.05 && speed > 1) {
        driveForce -= Math.sign(vLong) * (250 + coupledRpm * 0.12) * (gearRatio / 2);
      }
    }

    // Régime affiché : monte vite avec l'accélérateur, redescend vite quand on lâche.
    let targetRpm: number;
    if (shifting) targetRpm = coupledRpm * 0.8;
    else if (throttle > 0.05) targetRpm = Math.max(coupledRpm, s.idleRpm + throttle * 2600 * (1 - clamp(speed / 6, 0, 1)));
    else targetRpm = Math.max(s.idleRpm, coupledRpm * 0.62);
    targetRpm = clamp(targetRpm, s.idleRpm, s.redlineRpm + 150);
    const rpmRate = targetRpm > this.rpm ? 14000 : 11000;
    this.rpm += clamp(targetRpm - this.rpm, -rpmRate * dt, rpmRate * dt);

    // ---------- Charges sur les essieux (transfert de masse) ----------
    const L = this.wheelBase;
    const downforce = s.downforceCoef * vLong * vLong;
    const weight = s.mass * G;
    const transfer = (s.cgHeight / L) * s.mass * clamp(this.longAccel, -14, 10);
    const loadFront = Math.max(400, (weight * s.cgToRear) / L - transfer + downforce * 0.45);
    const loadRear = Math.max(400, (weight * s.cgToFront) / L + transfer + downforce * 0.55);

    // ---------- Freins ----------
    let brakeFront = 0;
    let brakeRear = 0;
    if (speed > 0.05) {
      const dir = Math.sign(vLong);
      brakeFront = -dir * brake * s.maxBrakeForce * s.brakeBiasFront;
      brakeRear = -dir * brake * s.maxBrakeForce * (1 - s.brakeBiasFront);
      if (input.handbrake) brakeRear += -dir * 4200;
    }

    // ---------- Forces longitudinales (limitées par l'adhérence) ----------
    const maxFront = grip * loadFront;
    const maxRear = grip * loadRear;
    const fxFront = clamp(brakeFront, -maxFront, maxFront);
    let fxRear = driveForce + brakeRear;
    // patinage léger : la propulsion ne peut pas dépasser l'adhérence
    fxRear = clamp(fxRear, -maxRear, maxRear);

    // ---------- Forces latérales des pneus ----------
    const vMin = 3.5;
    // vitesse de la roue avant dans le repère de la roue (braquée)
    const vfLong = vLong;
    const vfLat = vLat + s.cgToFront * this.yawRate;
    const cosD = Math.cos(delta);
    const sinD = Math.sin(delta);
    const wfLong = vfLong * cosD + vfLat * sinD;
    const wfLat = -vfLong * sinD + vfLat * cosD;
    const slipFront = Math.atan2(wfLat, Math.max(Math.abs(wfLong), vMin));

    const vrLat = vLat - s.cgToRear * this.yawRate;
    const slipRear = Math.atan2(vrLat, Math.max(Math.abs(vLong), vMin));
    this.rearSlipAngle = slipRear;

    // cercle d'adhérence : ce qui est utilisé pour accélérer/freiner n'est plus dispo pour tourner
    const latAvailFront = Math.sqrt(Math.max(0, maxFront * maxFront - fxFront * fxFront));
    let rearLatGrip = Math.sqrt(Math.max(0, maxRear * maxRear - fxRear * fxRear * 0.85));
    if (input.handbrake && speed > 2) rearLatGrip *= 0.5; // dérapage au frein à main

    let fyFront = -tyreCurve(slipFront) * latAvailFront;
    let fyRear = -tyreCurve(slipRear) * rearLatGrip;

    // à très basse vitesse on adoucit (évite les tremblements à l'arrêt)
    const lowSpeedFade = clamp(speed / 2.5, 0, 1);
    const latDamp = (1 - lowSpeedFade) * s.mass * 4;
    fyFront = fyFront * (0.35 + 0.65 * lowSpeedFade) - vfLat * latDamp * 0.5;
    fyRear = fyRear * (0.35 + 0.65 * lowSpeedFade) - vrLat * latDamp * 0.5;

    // ---------- Somme des forces (repère voiture) ----------
    // roue avant : force (fxFront, fyFront) dans le repère roue -> repère voiture
    const fFrontLong = fxFront * cosD - fyFront * sinD;
    const fFrontLat = fxFront * sinD + fyFront * cosD;

    let fLong = fFrontLong + fxRear;
    let fLat = fFrontLat + fyRear;

    // traînée de l'air + résistance au roulement
    const speedTot = Math.hypot(vLong, vLat);
    if (speedTot > 0.01) {
      let resist = s.dragCoef * speedTot * speedTot + s.rollingCoef * speedTot;
      if (this.surface === 'grass') resist += 1900 + 55 * speedTot; // l'herbe freine
      fLong -= (resist * vLong) / speedTot;
      fLat -= (resist * vLat) / speedTot;
    }

    // couple de lacet
    let torque = s.cgToFront * fFrontLat - s.cgToRear * fyRear;

    // ---------- Petite aide de stabilité (côté arcade) ----------
    // tire doucement la rotation vers la trajectoire "idéale" ; plus faible au frein à main
    if (speed > 3) {
      // limitée à ce que les pneus peuvent vraiment tenir (évite la toupie)
      const yawLimit = (grip * G * 1.05) / speed;
      const idealYaw = clamp((vLong * Math.tan(delta)) / L, -yawLimit, yawLimit);
      const assist = input.handbrake ? 0.6 : 2.6;
      torque += (idealYaw - this.yawRate) * assist * s.inertia;
    }

    // ---------- Intégration ----------
    const axLocal = fLong / s.mass;
    const ayLocal = fLat / s.mass;
    this.longAccel += (axLocal - this.longAccel) * Math.min(1, dt * 12);

    // repère voiture -> monde : avant = (sin, cos), gauche = (cos, -sin)
    this.vx += (axLocal * sinY + ayLocal * cosY) * dt;
    this.vz += (axLocal * cosY - ayLocal * sinY) * dt;
    this.yawRate += (torque / s.inertia) * dt;

    // à l'arrêt complet, on fige pour éviter de glisser tout seul
    const newSpeed = Math.hypot(this.vx, this.vz);
    if (newSpeed < 0.15 && throttle < 0.05) {
      this.vx *= 0.8;
      this.vz *= 0.8;
      this.yawRate *= 0.8;
    }
    if (speed < 0.5) this.yawRate *= 0.9;

    this.yaw += this.yawRate * dt;
    if (this.yaw > Math.PI) this.yaw -= 2 * Math.PI;
    else if (this.yaw < -Math.PI) this.yaw += 2 * Math.PI;
    this.x += this.vx * dt;
    this.z += this.vz * dt;

    // ---------- Pour le rendu ----------
    this.wheelSpinFront += (vLong / s.wheelRadius) * dt;
    const rearSpin =
      throttle > 0.5 && fxRear >= maxRear * 0.99 && this.gear === 1 ? Math.max(vLong, 12) : vLong;
    this.wheelSpinRear += input.handbrake && speed > 1 ? 0 : (rearSpin / s.wheelRadius) * dt;
    const slide = clamp((Math.abs(slipRear) - 0.12) / 0.25, 0, 1) * clamp(speed / 10, 0, 1);
    this.slideAmount += (slide - this.slideAmount) * Math.min(1, dt * 10);
  }

  private updateGearbox(vLong: number, throttle: number, brake: number, dt: number): void {
    const s = this.spec;
    if (this.shiftTimer > 0) this.shiftTimer -= dt;

    // marche arrière : à l'arrêt, garder le frein enfoncé un instant
    if (this.gear >= 1) {
      if (Math.abs(vLong) < 0.6 && brake > 0.5 && throttle < 0.1) {
        this.wantReverseTimer += dt;
        if (this.wantReverseTimer > 0.35) {
          this.gear = -1;
          this.wantReverseTimer = 0;
        }
      } else this.wantReverseTimer = 0;
    } else if (this.gear === -1) {
      if (vLong > -0.6 && throttle > 0.5 && brake < 0.1) {
        this.gear = 1;
      }
      return;
    }

    if (this.shiftTimer > 0 || this.gear < 1) return;
    const ratio = s.gears[this.gear - 1];
    const rpm = (Math.abs(vLong / s.wheelRadius) * ratio * s.finalDrive) / RPM_TO_RADS;

    if (rpm > s.upshiftRpm && this.gear < s.gears.length && throttle > 0.1) {
      this.gear++;
      this.shiftTimer = s.shiftTime;
    } else if (this.gear > 1) {
      const lower = s.gears[this.gear - 2];
      const rpmLower = (rpm * lower) / ratio;
      // rétrograde quand le régime est bas, ou plus tôt au freinage
      const threshold = brake > 0.3 ? 5200 : s.downshiftRpm;
      if (rpm < threshold && rpmLower < s.upshiftRpm - 600) {
        this.gear--;
        this.shiftTimer = s.shiftTime * 0.6;
      }
    }
  }
}

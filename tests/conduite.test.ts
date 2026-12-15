/**
 * Tests automatiques de la conduite (sans affichage).
 * Lancer : npm run test:conduite
 */
import { CarPhysics, PHYSICS_STEP, type DriveInput, type Surface } from '../src/conduite/physique-voiture';

let failures = 0;
function check(name: string, ok: boolean, detail: string): void {
  console.log(`${ok ? 'OK ' : 'ÉCHEC'}  ${name} — ${detail}`);
  if (!ok) failures++;
}

const input = (p: Partial<DriveInput>): DriveInput => ({ steer: 0, throttle: 0, brake: 0, handbrake: false, ...p });

function run(car: CarPhysics, seconds: number, inp: DriveInput, surface: Surface = 'road', each?: (t: number) => void): void {
  car.surface = surface;
  const n = Math.round(seconds / PHYSICS_STEP);
  for (let i = 0; i < n; i++) {
    car.step(inp);
    each?.(i * PHYSICS_STEP);
  }
}

// 1) Accélération et vitesse max
{
  const car = new CarPhysics();
  car.reset(0, 0, 0);
  let t100 = -1;
  let t200 = -1;
  let maxGear = 1;
  run(car, 60, input({ throttle: 1 }), 'road', (t) => {
    if (t100 < 0 && car.speedKmh >= 100) t100 = t;
    if (t200 < 0 && car.speedKmh >= 200) t200 = t;
    maxGear = Math.max(maxGear, car.gear);
  });
  check('0 à 100 km/h', t100 > 3 && t100 < 6.5, `${t100.toFixed(2)} s`);
  check('0 à 200 km/h', t200 > 9 && t200 < 22, `${t200.toFixed(2)} s`);
  check('Vitesse max ≈ 280 km/h', car.speedKmh > 265 && car.speedKmh < 295, `${car.speedKmh.toFixed(1)} km/h`);
  check('Boîte jusqu’en 6e', maxGear === 6, `rapport max ${maxGear}`);
  check('Reste en ligne droite', Math.abs(car.x) < 0.5, `écart ${car.x.toFixed(3)} m`);

  // 2) Le compte-tours redescend vite quand on lâche
  const rpmBefore = car.rpm;
  run(car, 0.3, input({}));
  check('Compte-tours redescend vite', car.rpm < rpmBefore - 1500, `${rpmBefore.toFixed(0)} → ${car.rpm.toFixed(0)} tr/min en 0,3 s`);

  // 3) Freinage depuis la vitesse max
  let dist = 0;
  const z0 = car.z;
  const v0 = car.speedKmh;
  let tStop = 0;
  run(car, 10, input({ brake: 1 }), 'road', (t) => {
    if (tStop === 0 && car.speedKmh < 1) tStop = t;
  });
  dist = car.z - z0;
  check('Freine fort', tStop > 0 && tStop < 7, `${v0.toFixed(0)} km/h → 0 en ${tStop.toFixed(2)} s, ${dist.toFixed(0)} m`);
}

// 4) Freinage 100 → 0
{
  const car = new CarPhysics();
  car.reset(0, 0, 0);
  run(car, 30, input({ throttle: 1 }), 'road');
  // remet à 100 km/h
  car.reset(0, 0, 0);
  car.vz = 100 / 3.6;
  car.gear = 3;
  const z0 = car.z;
  let stopZ = 0;
  run(car, 6, input({ brake: 1 }), 'road', () => {
    if (stopZ === 0 && car.speedKmh < 0.5) stopZ = car.z;
  });
  check('100 → 0 km/h', stopZ - z0 > 25 && stopZ - z0 < 45, `${(stopZ - z0).toFixed(1)} m`);
}

// 5) Virage à vitesse moyenne : la voiture tourne et ne part pas en toupie
{
  const car = new CarPhysics();
  car.reset(0, 0, 0);
  car.vz = 90 / 3.6;
  car.gear = 3;
  let maxSlip = 0;
  run(car, 4, input({ steer: 1, throttle: 0.4 }), 'road', () => {
    maxSlip = Math.max(maxSlip, Math.abs(car.rearSlipAngle));
  });
  check('Tourne à droite quand on braque à droite', car.yaw < -0.5, `cap ${car.yaw.toFixed(2)} rad`);
  check('Ne part pas en toupie à 90 km/h', maxSlip < 0.25, `dérive arrière max ${(maxSlip * 57.3).toFixed(1)}°`);
}

// 6) Réponse immédiate de la direction
{
  const car = new CarPhysics();
  car.reset(0, 0, 0);
  car.vz = 120 / 3.6;
  car.gear = 4;
  run(car, 0.25, input({ steer: -1, throttle: 0.5 }));
  check('Réagit en 0,25 s', car.yawRate > 0.2, `vitesse de rotation ${car.yawRate.toFixed(2)} rad/s`);
}

// 7) Frein à main : dérapage
{
  const car = new CarPhysics();
  car.reset(0, 0, 0);
  car.vz = 80 / 3.6;
  car.gear = 3;
  let maxSlip = 0;
  run(car, 1.2, input({ steer: 0.6, handbrake: true }), 'road', () => {
    maxSlip = Math.max(maxSlip, Math.abs(car.rearSlipAngle));
  });
  check('Dérape au frein à main', maxSlip > 0.25, `dérive arrière max ${(maxSlip * 57.3).toFixed(1)}°`);
}

// 8) Herbe : moins d'adhérence et ralentit
{
  const car = new CarPhysics();
  car.reset(0, 0, 0);
  car.vz = 150 / 3.6;
  car.gear = 4;
  run(car, 3, input({}), 'grass');
  const grassSpeed = car.speedKmh;
  const car2 = new CarPhysics();
  car2.reset(0, 0, 0);
  car2.vz = 150 / 3.6;
  car2.gear = 4;
  run(car2, 3, input({}), 'road');
  check('L’herbe ralentit', grassSpeed < car2.speedKmh - 25, `herbe ${grassSpeed.toFixed(0)} km/h / piste ${car2.speedKmh.toFixed(0)} km/h`);
}

// 9) Marche arrière
{
  const car = new CarPhysics();
  car.reset(0, 0, 0);
  run(car, 3, input({ brake: 1 }));
  check('Marche arrière (frein maintenu à l’arrêt)', car.gear === -1 && car.forwardSpeed < -2, `rapport ${car.gear}, vitesse ${car.forwardSpeed.toFixed(1)} m/s`);
}

// 10) Déterminisme : deux voitures identiques donnent exactement le même résultat
{
  const a = new CarPhysics();
  const b = new CarPhysics();
  a.reset(0, 0, 0);
  b.reset(0, 0, 0);
  for (let i = 0; i < 2000; i++) {
    const inp = input({ throttle: 1, steer: Math.sin(i * 0.01), handbrake: i % 400 < 50 });
    a.step(inp);
    b.step(inp);
  }
  check('Calcul identique (pas fixe)', a.x === b.x && a.z === b.z && a.yaw === b.yaw, `x=${a.x.toFixed(4)}`);
}

// 11) Pas de valeurs aberrantes en conduite chaotique
{
  const car = new CarPhysics();
  car.reset(0, 0, 0);
  let bad = false;
  for (let i = 0; i < 12000; i++) {
    car.surface = i % 900 < 300 ? 'grass' : 'road';
    car.step(input({ throttle: (i >> 6) % 2, brake: (i >> 8) % 3 === 0 ? 1 : 0, steer: Math.sin(i * 0.037) * 1.0, handbrake: (i >> 7) % 5 === 0 }));
    if (!Number.isFinite(car.x) || !Number.isFinite(car.yawRate) || Math.abs(car.yawRate) > 8) bad = true;
  }
  check('Stable en conduite chaotique', !bad, `vitesse finale ${car.speedKmh.toFixed(0)} km/h`);
}

console.log(failures === 0 ? '\nTous les tests de conduite passent.' : `\n${failures} test(s) en échec.`);
process.exit(failures === 0 ? 0 : 1);

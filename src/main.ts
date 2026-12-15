/**
 * Jeu GT — point d'entrée.
 * Assemble : scène 3D, circuit, voiture, conduite (pas fixe), caméra, commandes, interface.
 */
import * as THREE from 'three';
import './interface/style.css';
import { CarPhysics, PHYSICS_STEP } from './conduite/physique-voiture';
import { Track, BOUNDARY_DISTANCE } from './circuit/circuit';
import { createBlobShadow, createCar } from './voiture/modele-voiture';
import { ChaseCamera } from './camera/camera-poursuite';
import { Controls } from './commandes/commandes';
import { Hud } from './interface/hud';
import { SettingsPanel } from './interface/panneau-reglages';
import { Environment } from './scene/environnement';
import { settings, type Settings } from './reglages/reglages';

// ---------- Rendu ----------
const canvas = document.getElementById('scene') as HTMLCanvasElement;
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;

const scene = new THREE.Scene();
const env = new Environment(scene);

// ---------- Circuit ----------
const track = new Track();
scene.add(track.group);

// ---------- Voiture ----------
const car = createCar();
scene.add(car.root);
const blob = createBlobShadow();
scene.add(blob);

const physics = new CarPhysics();
const start = track.startPose();
physics.reset(start.x, start.z, start.yaw);
let trackIndex = start.index;

// état précédent, pour un affichage fluide entre deux pas de calcul
const prev = { x: physics.x, z: physics.z, yaw: physics.yaw };

// ---------- Caméra ----------
const s0 = settings.get();
const chase = new ChaseCamera(
  { distance: s0.cameraDistance, height: s0.cameraHeight, fov: s0.cameraFov },
  window.innerWidth / window.innerHeight,
);

// ---------- Interface et commandes ----------
const hud = new Hud(physics.spec.redlineRpm);
let paused = false;

const panel = new SettingsPanel({
  onOpen: () => {
    paused = true;
    controls.releaseAll();
  },
  onClose: () => {
    paused = false;
  },
  enableGyro: () => void controls.gyro.enable(),
  recenterGyro: () => controls.gyro.recenter(),
});

const gyroMsg = document.getElementById('gyro-msg')!;
const controls = new Controls(document.body, (status) => {
  document.body.dataset.gyro = status;
  panel.setGyroStatus(status);
  gyroMsg.textContent =
    status === 'denied'
      ? 'Gyroscope refusé. Ferme et rouvre la page, puis accepte.'
      : status === 'unavailable'
        ? 'Pas de gyroscope détecté. Choisis Flèches ou Volant dans les Réglages.'
        : status === 'waiting'
          ? 'Activation…'
          : '';
});
panel.setGyroStatus(controls.gyro.status);

document.getElementById('btn-gyro-enable')!.addEventListener('click', () => void controls.gyro.enable());
document.getElementById('btn-recenter')!.addEventListener('click', () => controls.gyro.recenter());

// ---------- Remettre sur la piste ----------
function resetOnTrack(): void {
  const info = track.query(physics.x, physics.z, trackIndex);
  const pose = track.poseAt(info.index);
  physics.reset(pose.x, pose.z, pose.yaw);
  trackIndex = pose.index;
  prev.x = physics.x;
  prev.z = physics.z;
  prev.yaw = physics.yaw;
  chase.snap();
}
document.getElementById('btn-reset')!.addEventListener('click', resetOnTrack);
controls.onResetKey = resetOnTrack;

// ---------- Réglages appliqués ----------
function applySettings(s: Readonly<Settings>): void {
  controls.setMode(s.steeringMode);
  controls.setGyro(s.gyroSensitivity, s.gyroInvert);
  chase.configure({ distance: s.cameraDistance, height: s.cameraHeight, fov: s.cameraFov });
  env.setQuality(s.highQuality);
  resize();
}
settings.onChange(applySettings);

function resize(): void {
  const w = window.innerWidth;
  const h = window.innerHeight;
  const maxDpr = settings.get().highQuality ? 2 : 1.25;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, maxDpr));
  renderer.setSize(w, h, false);
  chase.setAspect(w / h);
}
window.addEventListener('resize', resize);
window.addEventListener('orientationchange', () => setTimeout(resize, 200));
applySettings(settings.get());

// le gyroscope était choisi la dernière fois : Android l'active directement,
// l'iPhone demandera l'autorisation via le bouton "Activer le gyroscope"
if (settings.get().steeringMode === 'gyro' && !('requestPermission' in (window.DeviceOrientationEvent ?? {}))) {
  void controls.gyro.enable();
}

// empêche le zoom par pincement sur iPhone
document.addEventListener('gesturestart', (e) => e.preventDefault());
document.addEventListener('dblclick', (e) => e.preventDefault());

// ---------- Boucle de jeu ----------
let accumulator = 0;
let lastTime = performance.now();
let lastSpeed = 0;
let pitch = 0;
let roll = 0;

function physicsStep(input: ReturnType<Controls['read']>): void {
  const info = track.query(physics.x, physics.z, trackIndex);
  trackIndex = info.index;
  physics.surface = info.surface;

  prev.x = physics.x;
  prev.z = physics.z;
  prev.yaw = physics.yaw;
  physics.step(input, PHYSICS_STEP);

  // limite du terrain : on repousse doucement vers la piste
  if (info.lateral > BOUNDARY_DISTANCE) {
    const p = track.points[info.index];
    const side = track.sideOf(physics.x, physics.z, info.index);
    const nx = p.dz * side;
    const nz = -p.dx * side;
    physics.x = p.x + nx * BOUNDARY_DISTANCE;
    physics.z = p.z + nz * BOUNDARY_DISTANCE;
    const vOut = physics.vx * nx + physics.vz * nz;
    if (vOut > 0) {
      physics.vx -= nx * vOut * 1.4;
      physics.vz -= nz * vOut * 1.4;
    }
    physics.vx *= 0.97;
    physics.vz *= 0.97;
  }
}

function frame(now: number): void {
  requestAnimationFrame(frame);
  const dt = Math.min(0.1, (now - lastTime) / 1000);
  lastTime = now;

  const input = controls.read(dt, physics.speedKmh);

  if (!paused) {
    accumulator += dt;
    let steps = 0;
    while (accumulator >= PHYSICS_STEP && steps < 12) {
      physicsStep(input);
      accumulator -= PHYSICS_STEP;
      steps++;
    }
    if (steps === 12) accumulator = 0;
  }

  // position affichée = mélange entre les deux derniers pas (fluide à 60, 90 ou 120 Hz)
  const a = paused ? 1 : accumulator / PHYSICS_STEP;
  const x = prev.x + (physics.x - prev.x) * a;
  const z = prev.z + (physics.z - prev.z) * a;
  let dy = physics.yaw - prev.yaw;
  if (dy > Math.PI) dy -= Math.PI * 2;
  if (dy < -Math.PI) dy += Math.PI * 2;
  const yaw = prev.yaw + dy * a;

  // petits mouvements de caisse (roulis en virage, plongée au freinage)
  const fwd = physics.forwardSpeed;
  const accel = dt > 0 ? (fwd - lastSpeed) / dt : 0;
  lastSpeed = fwd;
  const latAcc = physics.yawRate * fwd;
  roll += (Math.max(-0.05, Math.min(0.05, latAcc * 0.0035)) - roll) * Math.min(1, dt * 8);
  pitch += (Math.max(-0.035, Math.min(0.035, -accel * 0.0022)) - pitch) * Math.min(1, dt * 8);
  const bump = physics.surface === 'grass' ? Math.sin(now * 0.05) * 0.012 * Math.min(1, physics.speedKmh / 40) : 0;

  car.root.position.set(x, bump, z);
  car.root.rotation.y = yaw;
  car.update(physics.steerAngle, physics.wheelSpinFront, physics.wheelSpinRear, input.brake > 0.1 && physics.gear !== -1, roll, pitch);
  blob.position.set(x, 0.05, z);
  blob.rotation.z = yaw;

  const shake = physics.surface === 'grass' ? Math.min(1, physics.speedKmh / 60) : physics.surface === 'kerb' ? Math.min(0.6, physics.speedKmh / 100) : 0;
  chase.update(dt, x, z, yaw, physics.vx, physics.vz, physics.speedKmh, shake);
  env.follow(x, z, chase.camera, scene);

  hud.update(dt, physics.speedKmh, physics.gear, physics.rpm, controls.steerValue);
  renderer.render(scene, chase.camera);
}

// on met en pause quand l'appli passe en arrière-plan
document.addEventListener('visibilitychange', () => {
  lastTime = performance.now();
  accumulator = 0;
});

requestAnimationFrame((t) => {
  lastTime = t;
  frame(t);
});

// pour les tests automatiques
(window as unknown as { __jeuGT: unknown }).__jeuGT = { physics, track, renderer, controls, scene, car };

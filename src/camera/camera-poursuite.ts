/**
 * Caméra derrière la voiture.
 * Distance, hauteur et angle de vue (champ de vision) réglables.
 * Elle suit en douceur, s'élargit un peu avec la vitesse et tremble légèrement dans l'herbe.
 */
import * as THREE from 'three';

export interface CameraSettings {
  distance: number;
  height: number;
  fov: number;
}

export class ChaseCamera {
  readonly camera: THREE.PerspectiveCamera;
  private cfg: CameraSettings;
  private camYaw = 0;
  private pos = new THREE.Vector3();
  private look = new THREE.Vector3();
  private initialized = false;
  private shakeT = 0;

  constructor(cfg: CameraSettings, aspect: number) {
    this.cfg = { ...cfg };
    this.camera = new THREE.PerspectiveCamera(cfg.fov, aspect, 0.2, 4000);
  }

  configure(cfg: CameraSettings): void {
    this.cfg = { ...cfg };
  }

  setAspect(aspect: number): void {
    this.camera.aspect = aspect;
    this.camera.updateProjectionMatrix();
  }

  /** Recaler la caméra d'un coup (après "Remettre sur la piste"). */
  snap(): void {
    this.initialized = false;
  }

  update(dt: number, carX: number, carZ: number, carYaw: number, velX: number, velZ: number, speedKmh: number, shake: number): void {
    const speed = Math.hypot(velX, velZ);
    // la caméra regarde surtout dans l'axe de la voiture, un peu dans le sens du déplacement en glisse
    let targetYaw = carYaw;
    if (speed > 4) {
      const velYaw = Math.atan2(velX, velZ);
      const fwdDot = Math.sin(carYaw) * velX + Math.cos(carYaw) * velZ;
      if (fwdDot > 0) targetYaw = carYaw + wrap(velYaw - carYaw) * 0.35;
    }
    if (!this.initialized) this.camYaw = targetYaw;
    this.camYaw += wrap(targetYaw - this.camYaw) * Math.min(1, dt * 7);

    const { distance, height, fov } = this.cfg;
    const extra = Math.min(speedKmh / 280, 1);
    const d = distance + extra * 0.9;
    const desired = new THREE.Vector3(
      carX - Math.sin(this.camYaw) * d,
      height + extra * 0.15,
      carZ - Math.cos(this.camYaw) * d,
    );
    const lookAt = new THREE.Vector3(
      carX + Math.sin(this.camYaw) * 3.5,
      0.9 + height * 0.18,
      carZ + Math.cos(this.camYaw) * 3.5,
    );

    if (!this.initialized) {
      this.pos.copy(desired);
      this.look.copy(lookAt);
      this.initialized = true;
    } else {
      // collée à la voiture à l'horizontale (pas de retard à haute vitesse), douce à la verticale
      this.pos.x = desired.x;
      this.pos.z = desired.z;
      this.pos.y += (desired.y - this.pos.y) * (1 - Math.exp(-dt * 8));
      this.look.copy(lookAt);
    }

    this.camera.position.copy(this.pos);
    if (shake > 0) {
      this.shakeT += dt * 40;
      this.camera.position.y += Math.sin(this.shakeT * 1.7) * 0.025 * shake;
      this.camera.position.x += Math.sin(this.shakeT * 2.3) * 0.015 * shake;
    }
    this.camera.lookAt(this.look);

    const targetFov = fov + extra * 8;
    if (Math.abs(this.camera.fov - targetFov) > 0.05) {
      this.camera.fov += (targetFov - this.camera.fov) * Math.min(1, dt * 4);
      this.camera.updateProjectionMatrix();
    }
  }
}

function wrap(a: number): number {
  while (a > Math.PI) a -= Math.PI * 2;
  while (a < -Math.PI) a += Math.PI * 2;
  return a;
}

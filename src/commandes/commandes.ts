/**
 * Toutes les commandes réunies : tactile (flèches, volant, pédales, frein à main),
 * gyroscope et clavier (pour tester sur ordinateur).
 * Plusieurs doigts peuvent appuyer en même temps (chaque doigt est suivi séparément).
 */
import type { DriveInput } from '../conduite/physique-voiture';
import type { SteeringMode } from '../reglages/reglages';
import { GyroSteering, type GyroStatus } from './gyroscope';

/** Bouton qui reste "appuyé" tant qu'au moins un doigt est dessus. */
class HoldButton {
  readonly el: HTMLElement;
  private pointers = new Set<number>();

  constructor(el: HTMLElement) {
    this.el = el;
    el.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      this.pointers.add(e.pointerId);
      try {
        el.setPointerCapture(e.pointerId);
      } catch {
        /* rien */
      }
      el.classList.add('pressed');
    });
    const up = (e: PointerEvent) => {
      this.pointers.delete(e.pointerId);
      if (this.pointers.size === 0) el.classList.remove('pressed');
    };
    el.addEventListener('pointerup', up);
    el.addEventListener('pointercancel', up);
    el.addEventListener('lostpointercapture', up);
  }

  get pressed(): boolean {
    return this.pointers.size > 0;
  }

  release(): void {
    this.pointers.clear();
    this.el.classList.remove('pressed');
  }
}

/** Volant à l'écran : on le fait tourner avec le doigt, il revient au centre quand on lâche. */
class TouchWheel {
  readonly el: HTMLElement;
  private rim: HTMLElement;
  private pointerId: number | null = null;
  private startFinger = 0;
  private startRot = 0;
  /** rotation actuelle (degrés) */
  rot = 0;
  static readonly MAX = 120;

  constructor(el: HTMLElement, rim: HTMLElement) {
    this.el = el;
    this.rim = rim;
    el.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      if (this.pointerId !== null) return;
      this.pointerId = e.pointerId;
      try {
        el.setPointerCapture(e.pointerId);
      } catch {
        /* rien */
      }
      this.startFinger = this.fingerAngle(e);
      this.startRot = this.rot;
    });
    el.addEventListener('pointermove', (e) => {
      if (e.pointerId !== this.pointerId) return;
      let d = this.fingerAngle(e) - this.startFinger;
      if (d > 180) d -= 360;
      if (d < -180) d += 360;
      this.rot = Math.max(-TouchWheel.MAX, Math.min(TouchWheel.MAX, this.startRot + d));
      // si on dépasse la butée, on recale le point de départ (le volant "suit" le doigt)
      if (Math.abs(this.startRot + d) > TouchWheel.MAX) {
        this.startRot = this.rot;
        this.startFinger = this.fingerAngle(e);
      }
    });
    const up = (e: PointerEvent) => {
      if (e.pointerId === this.pointerId) this.pointerId = null;
    };
    el.addEventListener('pointerup', up);
    el.addEventListener('pointercancel', up);
    el.addEventListener('lostpointercapture', up);
  }

  private fingerAngle(e: PointerEvent): number {
    const r = this.el.getBoundingClientRect();
    const cx = r.left + r.width / 2;
    const cy = r.top + r.height / 2;
    return (Math.atan2(e.clientX - cx, cy - e.clientY) * 180) / Math.PI;
  }

  update(dt: number): void {
    if (this.pointerId === null) {
      // retour au centre, rapide
      this.rot *= Math.exp(-dt * 14);
      if (Math.abs(this.rot) < 0.2) this.rot = 0;
    }
    this.rim.style.transform = `rotate(${this.rot.toFixed(1)}deg)`;
  }

  get value(): number {
    return this.rot / TouchWheel.MAX;
  }

  release(): void {
    this.pointerId = null;
  }
}

export class Controls {
  readonly gyro: GyroSteering;
  private mode: SteeringMode = 'arrows';
  private gyroSensitivity = 1;
  private gyroInvert = false;

  private left: HoldButton;
  private right: HoldButton;
  private throttleBtn: HoldButton;
  private brakeBtn: HoldButton;
  private handbrakeBtn: HoldButton;
  private wheel: TouchWheel;

  private keys = new Set<string>();
  private digitalSteer = 0;
  /** dernière valeur de direction (-1…1), pour l'affichage */
  steerValue = 0;

  onResetKey?: () => void;

  constructor(root: HTMLElement, onGyroStatus: (s: GyroStatus) => void) {
    const q = (id: string) => root.querySelector<HTMLElement>(`#${id}`)!;
    this.left = new HoldButton(q('btn-left'));
    this.right = new HoldButton(q('btn-right'));
    this.throttleBtn = new HoldButton(q('btn-throttle'));
    this.brakeBtn = new HoldButton(q('btn-brake'));
    this.handbrakeBtn = new HoldButton(q('btn-handbrake'));
    this.wheel = new TouchWheel(q('touch-wheel'), q('touch-wheel-rim'));
    this.gyro = new GyroSteering(onGyroStatus);

    window.addEventListener('keydown', (e) => {
      if (e.target instanceof HTMLInputElement) return;
      this.keys.add(e.code);
      if (e.code === 'KeyR' && !e.repeat) this.onResetKey?.();
      if (e.code.startsWith('Arrow') || e.code === 'Space') e.preventDefault();
    });
    window.addEventListener('keyup', (e) => this.keys.delete(e.code));
    window.addEventListener('blur', () => this.releaseAll());
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) this.releaseAll();
    });
  }

  setMode(mode: SteeringMode): void {
    this.mode = mode;
    document.body.dataset.steering = mode;
    if (mode !== 'gyro' && this.gyro.status !== 'off') this.gyro.disable();
  }

  setGyro(sensitivity: number, invert: boolean): void {
    this.gyroSensitivity = sensitivity;
    this.gyroInvert = invert;
  }

  releaseAll(): void {
    this.keys.clear();
    for (const b of [this.left, this.right, this.throttleBtn, this.brakeBtn, this.handbrakeBtn]) b.release();
    this.wheel.release();
  }

  private key(...codes: string[]): boolean {
    return codes.some((c) => this.keys.has(c));
  }

  /** Lit toutes les commandes. dt = temps depuis l'image précédente. */
  read(dt: number, speedKmh: number): DriveInput {
    this.wheel.update(dt);

    const kLeft = this.key('ArrowLeft', 'KeyA', 'KeyQ');
    const kRight = this.key('ArrowRight', 'KeyD');
    const tLeft = this.mode === 'arrows' && this.left.pressed;
    const tRight = this.mode === 'arrows' && this.right.pressed;
    const dl = kLeft || tLeft;
    const dr = kRight || tRight;

    // direction "tout ou rien" adoucie : monte vite, revient encore plus vite.
    // un peu plus douce à haute vitesse pour rester précise.
    const target = (dr ? 1 : 0) - (dl ? 1 : 0);
    const rise = 9 - Math.min(speedKmh / 280, 1) * 4.5;
    const rate = target === 0 || Math.sign(target) !== Math.sign(this.digitalSteer) ? 14 : rise;
    const diff = target - this.digitalSteer;
    this.digitalSteer += Math.max(-rate * dt, Math.min(rate * dt, diff));

    let steer = this.digitalSteer;
    if (!dl && !dr) {
      if (this.mode === 'wheel') steer = this.wheel.value;
      else if (this.mode === 'gyro') steer = this.gyro.steer(this.gyroSensitivity, this.gyroInvert);
    }
    this.steerValue = steer;

    return {
      steer,
      throttle: this.throttleBtn.pressed || this.key('ArrowUp', 'KeyW', 'KeyZ') ? 1 : 0,
      brake: this.brakeBtn.pressed || this.key('ArrowDown', 'KeyS') ? 1 : 0,
      handbrake: this.handbrakeBtn.pressed || this.key('Space'),
    };
  }
}

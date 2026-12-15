/**
 * Direction au gyroscope : on tourne le téléphone comme un volant.
 *
 * On calcule où se trouve "le bas" (la gravité) dans le plan de l'écran, à partir de
 * l'orientation du téléphone (données déjà fusionnées avec le gyroscope = très réactif).
 * Ça marche même si le téléphone est plus ou moins penché vers soi.
 */

type PermissionFn = () => Promise<'granted' | 'denied'>;

export type GyroStatus = 'off' | 'needs-permission' | 'waiting' | 'active' | 'denied' | 'unavailable';

const DEG = Math.PI / 180;

export class GyroSteering {
  status: GyroStatus = 'off';
  /** angle actuel (degrés), avant recentrage */
  private rawAngle = 0;
  private zero = 0;
  private hasData = false;
  private lastScreen = 0;
  private listening = false;
  private onStatus?: (s: GyroStatus) => void;

  constructor(onStatus?: (s: GyroStatus) => void) {
    this.onStatus = onStatus;
  }

  /** Vrai sur iPhone : il faut demander l'autorisation après un toucher de l'écran. */
  static needsPermission(): boolean {
    const D = (window as unknown as { DeviceOrientationEvent?: { requestPermission?: PermissionFn } }).DeviceOrientationEvent;
    return !!D && typeof D.requestPermission === 'function';
  }

  /** À appeler depuis un toucher/clic (obligatoire sur iPhone). */
  async enable(): Promise<void> {
    if (!('DeviceOrientationEvent' in window)) {
      this.setStatus('unavailable');
      return;
    }
    if (GyroSteering.needsPermission()) {
      try {
        const D = (window as unknown as { DeviceOrientationEvent: { requestPermission: PermissionFn } }).DeviceOrientationEvent;
        const res = await D.requestPermission();
        if (res !== 'granted') {
          this.setStatus('denied');
          return;
        }
      } catch {
        this.setStatus('denied');
        return;
      }
    }
    this.listen();
    if (!this.hasData) {
      this.setStatus('waiting');
      // si aucune donnée n'arrive (ordinateur, capteur absent), on le signale
      window.setTimeout(() => {
        if (!this.hasData && this.status === 'waiting') this.setStatus('unavailable');
      }, 2500);
    }
  }

  disable(): void {
    if (this.listening) window.removeEventListener('deviceorientation', this.handle);
    this.listening = false;
    this.setStatus('off');
  }

  /** Le volant "droit" devient la position actuelle du téléphone. */
  recenter(): void {
    this.zero = this.rawAngle;
  }

  /**
   * Direction de -1 à +1.
   * @param sensitivity 1 = il faut tourner de 30° pour braquer à fond ; 2 = 15°, etc.
   */
  steer(sensitivity: number, invert: boolean): number {
    if (!this.hasData) return 0;
    let a = this.rawAngle - this.zero;
    if (a > 180) a -= 360;
    if (a < -180) a += 360;
    const fullLock = 30 / Math.max(0.1, sensitivity);
    const dead = 0.6;
    const sign = Math.sign(a);
    const mag = Math.max(0, Math.abs(a) - dead);
    let s = (sign * mag) / fullLock;
    if (invert) s = -s;
    return Math.max(-1, Math.min(1, s));
  }

  private listen(): void {
    if (this.listening) return;
    window.addEventListener('deviceorientation', this.handle);
    this.listening = true;
  }

  private setStatus(s: GyroStatus): void {
    this.status = s;
    this.onStatus?.(s);
  }

  private handle = (e: DeviceOrientationEvent): void => {
    if (e.beta === null || e.gamma === null) return;
    const b = e.beta * DEG;
    const g = e.gamma * DEG;
    // gravité ("le bas") dans le repère du téléphone (en portrait)
    const dx = Math.cos(b) * Math.sin(g);
    const dy = -Math.sin(b);
    // passage au repère de l'écran selon l'orientation (paysage gauche/droite)
    const scr = screenAngle();
    const angle = scr * DEG;
    const sx = dx * Math.cos(angle) - dy * Math.sin(angle);
    const sy = dx * Math.sin(angle) + dy * Math.cos(angle);
    // téléphone presque à plat : la mesure n'est plus fiable, on garde la dernière
    if (sx * sx + sy * sy < 0.04) return;
    // tourner le téléphone vers la droite (sens des aiguilles) => angle positif
    this.rawAngle = Math.atan2(sx, -sy) / DEG;
    if (this.hasData && scr !== this.lastScreen) this.zero = Math.round(this.rawAngle / 90) * 90; // l'écran a pivoté
    this.lastScreen = scr;
    if (!this.hasData) {
      // sécurité : si l'orientation de l'écran est mal signalée par le téléphone,
      // on cale le "droit" sur le quart de tour le plus proche
      this.zero = Math.round(this.rawAngle / 90) * 90;
      this.hasData = true;
      this.setStatus('active');
    }
  };
}

function screenAngle(): number {
  const so = (screen as Screen & { orientation?: { angle?: number } }).orientation;
  if (so && typeof so.angle === 'number') return so.angle;
  const wo = (window as unknown as { orientation?: number }).orientation;
  return typeof wo === 'number' ? wo : 0;
}

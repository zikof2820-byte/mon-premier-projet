/**
 * Affichage pendant la course : vitesse (km/h), rapport, compte-tours, images/seconde.
 */

export class Hud {
  private speedEl: HTMLElement;
  private gearEl: HTMLElement;
  private fpsEl: HTMLElement;
  private gyroNeedle: HTMLElement;
  private ctx: CanvasRenderingContext2D;
  private canvas: HTMLCanvasElement;
  private lastSpeed = -1;
  private lastGear = '';
  private lastRpmDrawn = -1;
  private fpsFrames = 0;
  private fpsTime = 0;
  private readonly redline: number;
  private readonly maxRpm = 8500;

  constructor(redline: number) {
    this.redline = redline;
    this.speedEl = document.getElementById('speed')!;
    this.gearEl = document.getElementById('gear')!;
    this.fpsEl = document.getElementById('fps')!;
    this.gyroNeedle = document.getElementById('gyro-needle')!;
    this.canvas = document.getElementById('tacho') as HTMLCanvasElement;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    this.canvas.width = 260 * dpr;
    this.canvas.height = 150 * dpr;
    this.ctx = this.canvas.getContext('2d')!;
    this.ctx.scale(dpr, dpr);
  }

  update(dt: number, speedKmh: number, gear: number, rpm: number, steer: number): void {
    const sp = Math.round(speedKmh);
    if (sp !== this.lastSpeed) {
      this.speedEl.textContent = String(sp);
      this.lastSpeed = sp;
    }
    const g = gear === -1 ? 'R' : gear === 0 ? 'N' : String(gear);
    if (g !== this.lastGear) {
      this.gearEl.textContent = g;
      this.lastGear = g;
    }
    if (Math.abs(rpm - this.lastRpmDrawn) > 15) {
      this.drawTacho(rpm);
      this.lastRpmDrawn = rpm;
    }
    this.gyroNeedle.style.transform = `translateX(${(steer * 77).toFixed(1)}px)`;

    this.fpsFrames++;
    this.fpsTime += dt;
    if (this.fpsTime >= 0.5) {
      this.fpsEl.textContent = `${Math.round(this.fpsFrames / this.fpsTime)} images/s`;
      this.fpsFrames = 0;
      this.fpsTime = 0;
    }
  }

  private drawTacho(rpm: number): void {
    const ctx = this.ctx;
    const cx = 130;
    const cy = 128;
    const r = 108;
    const a0 = Math.PI * 1.08;
    const a1 = Math.PI * 1.92;
    const toA = (v: number) => a0 + (a1 - a0) * Math.min(1, Math.max(0, v / this.maxRpm));
    ctx.clearRect(0, 0, 260, 150);

    // fond de l'arc
    ctx.lineCap = 'round';
    ctx.lineWidth = 14;
    ctx.strokeStyle = 'rgba(15,18,26,0.6)';
    ctx.beginPath();
    ctx.arc(cx, cy, r, a0, a1);
    ctx.stroke();

    // zone rouge
    ctx.lineCap = 'butt';
    ctx.lineWidth = 14;
    ctx.strokeStyle = 'rgba(220,40,40,0.45)';
    ctx.beginPath();
    ctx.arc(cx, cy, r, toA(this.redline), a1);
    ctx.stroke();

    // aiguille "remplie"
    const near = rpm > this.redline - 600;
    ctx.lineCap = 'round';
    ctx.lineWidth = 10;
    ctx.strokeStyle = near ? '#ff3030' : '#ff6a13';
    ctx.beginPath();
    ctx.arc(cx, cy, r, a0, toA(rpm));
    ctx.stroke();

    // graduations (x1000 tr/min)
    ctx.fillStyle = 'rgba(255,255,255,0.8)';
    ctx.font = '600 10px -apple-system, Roboto, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    for (let k = 0; k <= 8; k++) {
      const a = toA(k * 1000);
      ctx.fillText(String(k), cx + Math.cos(a) * (r - 20), cy + Math.sin(a) * (r - 20));
    }
    ctx.font = '9px -apple-system, Roboto, sans-serif';
    ctx.fillStyle = 'rgba(255,255,255,0.55)';
    ctx.fillText('x1000 tr/min', cx, cy - 2);
  }
}

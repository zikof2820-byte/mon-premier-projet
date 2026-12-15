/**
 * Panneau Réglages : direction, gyroscope, caméra, graphismes.
 * Chaque changement est enregistré tout de suite.
 */
import { LIMITS, settings, type Settings, type SteeringMode } from '../reglages/reglages';
import type { GyroStatus } from '../commandes/gyroscope';

const GYRO_TEXT: Record<GyroStatus, string> = {
  off: 'Gyroscope éteint',
  'needs-permission': 'Autorisation nécessaire',
  waiting: 'En attente du capteur…',
  active: 'Gyroscope actif ✓',
  denied: 'Autorisation refusée. Sur iPhone : ferme et rouvre la page, puis accepte.',
  unavailable: 'Pas de gyroscope détecté sur cet appareil',
};

export interface SettingsPanelHooks {
  onOpen(): void;
  onClose(): void;
  /** appelé lors d'un toucher (obligatoire pour l'autorisation iPhone) */
  enableGyro(): void;
  recenterGyro(): void;
}

export class SettingsPanel {
  private root = document.getElementById('settings')!;
  private hooks: SettingsPanelHooks;

  constructor(hooks: SettingsPanelHooks) {
    this.hooks = hooks;
    const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

    $('btn-settings').addEventListener('click', () => this.open());
    $('btn-close-settings').addEventListener('click', () => this.close());
    this.root.addEventListener('pointerdown', (e) => {
      if (e.target === this.root) this.close();
    });

    // Direction
    const seg = $('seg-steering');
    seg.querySelectorAll<HTMLButtonElement>('button').forEach((b) => {
      b.addEventListener('click', () => {
        const mode = b.dataset.mode as SteeringMode;
        settings.set('steeringMode', mode);
        if (mode === 'gyro') this.hooks.enableGyro(); // dans le toucher : OK pour l'iPhone
      });
    });

    // Curseurs
    this.slider('in-gyro-sens', 'out-gyro-sens', 'gyroSensitivity', (v) => `${Math.round(v * 100)} %`);
    this.slider('in-cam-dist', 'out-cam-dist', 'cameraDistance', (v) => `${v.toFixed(1)} m`);
    this.slider('in-cam-height', 'out-cam-height', 'cameraHeight', (v) => `${v.toFixed(1)} m`);
    this.slider('in-cam-fov', 'out-cam-fov', 'cameraFov', (v) => `${Math.round(v)}°`);

    const invert = $<HTMLInputElement>('in-gyro-invert');
    invert.addEventListener('change', () => settings.set('gyroInvert', invert.checked));
    const quality = $<HTMLInputElement>('in-quality');
    quality.addEventListener('change', () => settings.set('highQuality', quality.checked));

    $('btn-recenter-2').addEventListener('click', () => this.hooks.recenterGyro());
    $('btn-defaults').addEventListener('click', () => settings.reset());

    settings.onChange((s) => this.refresh(s));
    this.refresh(settings.get());
  }

  get isOpen(): boolean {
    return !this.root.classList.contains('hidden');
  }

  open(): void {
    this.root.classList.remove('hidden');
    this.hooks.onOpen();
  }

  close(): void {
    this.root.classList.add('hidden');
    this.hooks.onClose();
  }

  setGyroStatus(s: GyroStatus): void {
    document.getElementById('gyro-status-text')!.textContent = GYRO_TEXT[s];
  }

  private slider(inputId: string, outId: string, key: 'gyroSensitivity' | 'cameraDistance' | 'cameraHeight' | 'cameraFov', fmt: (v: number) => string): void {
    const input = document.getElementById(inputId) as HTMLInputElement;
    const out = document.getElementById(outId)!;
    const [min, max, step] = LIMITS[key];
    input.min = String(min);
    input.max = String(max);
    input.step = String(step);
    input.addEventListener('input', () => {
      const v = Number(input.value);
      out.textContent = fmt(v);
      settings.set(key, v);
    });
  }

  private refresh(s: Readonly<Settings>): void {
    document.querySelectorAll<HTMLButtonElement>('#seg-steering button').forEach((b) => {
      b.classList.toggle('active', b.dataset.mode === s.steeringMode);
    });
    document.getElementById('gyro-settings')!.style.display = s.steeringMode === 'gyro' ? '' : 'none';
    const set = (inputId: string, outId: string, v: number, fmt: (v: number) => string) => {
      (document.getElementById(inputId) as HTMLInputElement).value = String(v);
      document.getElementById(outId)!.textContent = fmt(v);
    };
    set('in-gyro-sens', 'out-gyro-sens', s.gyroSensitivity, (v) => `${Math.round(v * 100)} %`);
    set('in-cam-dist', 'out-cam-dist', s.cameraDistance, (v) => `${v.toFixed(1)} m`);
    set('in-cam-height', 'out-cam-height', s.cameraHeight, (v) => `${v.toFixed(1)} m`);
    set('in-cam-fov', 'out-cam-fov', s.cameraFov, (v) => `${Math.round(v)}°`);
    (document.getElementById('in-gyro-invert') as HTMLInputElement).checked = s.gyroInvert;
    (document.getElementById('in-quality') as HTMLInputElement).checked = s.highQuality;
  }
}

/**
 * Réglages du joueur, enregistrés dans le téléphone (localStorage).
 * Ils restent quand on ferme le jeu.
 */

export type SteeringMode = 'arrows' | 'wheel' | 'gyro';

export interface Settings {
  steeringMode: SteeringMode;
  /** degrés d'inclinaison du téléphone pour braquer à fond (petit = très sensible) */
  gyroSensitivity: number;
  gyroInvert: boolean;
  cameraDistance: number;
  cameraHeight: number;
  /** angle de vue (champ de vision) en degrés */
  cameraFov: number;
  highQuality: boolean;
}

const STORAGE_KEY = 'jeu-gt.reglages.v1';

export const DEFAULT_SETTINGS: Settings = {
  steeringMode: 'arrows',
  gyroSensitivity: 1,
  gyroInvert: false,
  cameraDistance: 6.2,
  cameraHeight: 2.1,
  cameraFov: 62,
  highQuality: true,
};

/** Limites des curseurs (min, max, pas) */
export const LIMITS = {
  gyroSensitivity: [0.4, 2.5, 0.05],
  cameraDistance: [3.5, 12, 0.1],
  cameraHeight: [0.8, 5, 0.1],
  cameraFov: [45, 85, 1],
} as const;

type Listener = (s: Settings) => void;

class SettingsStore {
  private data: Settings;
  private listeners: Listener[] = [];

  constructor() {
    this.data = { ...DEFAULT_SETTINGS, ...this.load() };
  }

  get(): Readonly<Settings> {
    return this.data;
  }

  set<K extends keyof Settings>(key: K, value: Settings[K]): void {
    this.data[key] = value;
    this.save();
    for (const l of this.listeners) l(this.data);
  }

  onChange(l: Listener): void {
    this.listeners.push(l);
  }

  reset(): void {
    this.data = { ...DEFAULT_SETTINGS };
    this.save();
    for (const l of this.listeners) l(this.data);
  }

  private load(): Partial<Settings> {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return {};
      const parsed = JSON.parse(raw) as Partial<Settings>;
      const out: Partial<Settings> = {};
      if (parsed.steeringMode === 'arrows' || parsed.steeringMode === 'wheel' || parsed.steeringMode === 'gyro')
        out.steeringMode = parsed.steeringMode;
      for (const k of ['gyroSensitivity', 'cameraDistance', 'cameraHeight', 'cameraFov'] as const) {
        const v = parsed[k];
        if (typeof v === 'number' && Number.isFinite(v)) {
          const [min, max] = LIMITS[k];
          out[k] = Math.min(max, Math.max(min, v));
        }
      }
      if (typeof parsed.gyroInvert === 'boolean') out.gyroInvert = parsed.gyroInvert;
      if (typeof parsed.highQuality === 'boolean') out.highQuality = parsed.highQuality;
      return out;
    } catch {
      return {};
    }
  }

  private save(): void {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(this.data));
    } catch {
      /* stockage indisponible (navigation privée) : on ignore */
    }
  }
}

export const settings = new SettingsStore();

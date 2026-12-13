import { colors } from '@/theme';
import type { ItemStatus, ShipmentStatus } from './demo';

export const ITEM_STATUS: Record<ItemStatus, { label: string; color: string; bg: string }> = {
  en_stock: { label: 'En stock', color: colors.primaryDark, bg: colors.primarySoft },
  brouillon: { label: 'Brouillon', color: colors.neutral, bg: colors.neutralSoft },
  reserve: { label: 'Réservé', color: colors.warning, bg: colors.warningSoft },
  vendu: { label: 'Vendu', color: colors.success, bg: colors.successSoft },
};

export const SHIPMENT_STATUS: Record<
  ShipmentStatus,
  { label: string; color: string; bg: string; icon: 'time-outline' | 'car-outline' | 'checkmark-circle-outline' | 'alert-circle-outline' }
> = {
  a_expedier: { label: 'À expédier', color: colors.warning, bg: colors.warningSoft, icon: 'time-outline' },
  en_cours: { label: 'En cours', color: colors.info, bg: colors.infoSoft, icon: 'car-outline' },
  livre: { label: 'Livré', color: colors.success, bg: colors.successSoft, icon: 'checkmark-circle-outline' },
  incident: { label: 'Incident', color: colors.danger, bg: colors.dangerSoft, icon: 'alert-circle-outline' },
};

export const CONDITIONS = [
  'Neuf avec étiquette',
  'Neuf sans étiquette',
  'Très bon état',
  'Bon état',
  'Satisfaisant',
];

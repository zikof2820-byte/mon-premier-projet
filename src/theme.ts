export const colors = {
  primary: '#7C3AED',
  primaryDark: '#5B21B6',
  primarySoft: '#EDE6FD',
  primaryTint: '#F5F1FE',
  bg: '#F7F5FB',
  card: '#FFFFFF',
  text: '#1E1533',
  textMuted: '#6B6580',
  border: '#E8E4F0',
  success: '#15803D',
  successSoft: '#DCFCE7',
  warning: '#B45309',
  warningSoft: '#FEF3C7',
  info: '#1D4ED8',
  infoSoft: '#DBEAFE',
  danger: '#B91C1C',
  dangerSoft: '#FEE2E2',
  neutral: '#475569',
  neutralSoft: '#EEF0F4',
};

export const radius = {
  sm: 10,
  md: 16,
  lg: 22,
  pill: 999,
};

export const shadow = {
  shadowColor: '#2A1060',
  shadowOpacity: 0.06,
  shadowRadius: 12,
  shadowOffset: { width: 0, height: 4 },
  elevation: 2,
};

export const euro = (n: number) =>
  `${n.toLocaleString('fr-FR', { minimumFractionDigits: 0, maximumFractionDigits: 2 })} €`;

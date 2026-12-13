import type { GarmentType } from './demo';

export const OTHER = 'Autre';
export const NO_BRAND = 'Sans marque';

export const BRANDS = [
  'Zara',
  'H&M',
  'Mango',
  'Nike',
  'Adidas',
  "Levi's",
  'Ralph Lauren',
  'Sézane',
  'Uniqlo',
  'Carhartt',
  'The North Face',
  'Kiabi',
  NO_BRAND,
  OTHER,
];

/** Couleurs proposées, avec la teinte utilisée pour l'illustration. */
export const COLORS: { name: string; hex: string }[] = [
  { name: 'Noir', hex: '#1F1F23' },
  { name: 'Blanc', hex: '#FFFFFF' },
  { name: 'Gris', hex: '#9CA3AF' },
  { name: 'Beige', hex: '#D6C2A1' },
  { name: 'Marron', hex: '#7A5236' },
  { name: 'Bleu', hex: '#4A6FA5' },
  { name: 'Bleu marine', hex: '#1E3A5F' },
  { name: 'Rouge', hex: '#B91C1C' },
  { name: 'Rose', hex: '#EC8FB5' },
  { name: 'Vert', hex: '#2F6B4F' },
  { name: 'Jaune', hex: '#E9C46A' },
  { name: 'Violet', hex: '#7C3AED' },
  { name: 'Multicolore', hex: '#C2643E' },
  { name: OTHER, hex: '#94A3B8' },
];

export const GARMENT_TYPES: { key: GarmentType; label: string; backdrop: string }[] = [
  { key: 'tshirt', label: 'T-shirt', backdrop: '#EDE6FD' },
  { key: 'sweat', label: 'Pull / sweat', backdrop: '#EEF0F4' },
  { key: 'chemise', label: 'Chemise', backdrop: '#EAF2FB' },
  { key: 'veste', label: 'Veste', backdrop: '#ECECEF' },
  { key: 'jean', label: 'Pantalon', backdrop: '#E3ECF7' },
  { key: 'robe', label: 'Robe', backdrop: '#FCE7F3' },
  { key: 'jupe', label: 'Jupe', backdrop: '#E1F0E8' },
  { key: 'baskets', label: 'Chaussures', backdrop: '#E6E1F3' },
  { key: 'sac', label: 'Sac', backdrop: '#F6EBDD' },
];

export const hueForColor = (name: string) =>
  COLORS.find((c) => c.name.toLowerCase() === name.trim().toLowerCase())?.hex ?? '#94A3B8';

export const backdropForType = (t: GarmentType) => GARMENT_TYPES.find((g) => g.key === t)?.backdrop ?? '#EEF0F4';

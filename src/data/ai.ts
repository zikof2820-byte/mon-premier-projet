/**
 * IA de Revendo — MODE DÉMO.
 *
 * L'IA n'est pas encore branchée : `analyzePhotos` renvoie des résultats d'exemple réalistes
 * pour pouvoir tester tout le parcours. La vraie IA remplacera uniquement le contenu de
 * `analyzePhotos` (même entrée, même format de sortie).
 *
 * Revendo ne se connecte à aucune plateforme de vente : tout part des photos de l'utilisateur.
 */
import type { GarmentType } from './demo';

export type ListingFields = {
  name: string;
  brand: string;
  size: string;
  color: string;
  condition: string;
};

export type Listing = { title: string; description: string; keywords: string[] };

export type PriceEstimate = {
  /** Prix conseillé */
  recommended: number;
  /** Bas de fourchette : vente rapide */
  quick: number;
  /** Haut de fourchette : prix max */
  max: number;
  explanation: string;
};

export type AiResult = {
  garment: GarmentType;
  fields: ListingFields;
  /** La taille était-elle lisible sur les photos ? */
  sizeVisible: boolean;
  /** Défauts visibles sur les photos (toujours mentionnés dans la description) */
  defects: string[];
  listing: Listing;
  estimate: PriceEstimate;
};

const DEMO_RESULTS: AiResult[] = [
  {
    garment: 'sweat',
    fields: { name: 'Pull col rond', brand: 'Ralph Lauren', size: 'M', color: 'Bleu marine', condition: 'Très bon état' },
    sizeVisible: true,
    defects: ['Légère bouloche sous les bras'],
    listing: {
      title: 'Pull Ralph Lauren bleu marine 🐎 logo brodé – Taille M',
      description: [
        'Joli pull col rond Ralph Lauren bleu marine, avec le petit logo cavalier brodé sur la poitrine. Maille douce en coton, coupe classique qui va avec tout.',
        '',
        '✨ État : Très bon état',
        '📏 Taille : M',
        '🎨 Couleur : Bleu marine',
        '',
        '⚠️ Défaut visible : légère bouloche sous les bras (voir photo détail).',
        '',
        "Envoi rapide et soigné sous 24–48 h. N'hésite pas si tu as une question !",
      ].join('\n'),
      keywords: ['ralph lauren', 'pull', 'bleu marine', 'col rond', 'preppy', 'logo brodé', 'coton'],
    },
    estimate: {
      recommended: 35,
      quick: 28,
      max: 45,
      explanation:
        'Les pulls Ralph Lauren en très bon état partent en général entre 28 et 45 €. La légère bouloche limite un peu le prix max.',
    },
  },
  {
    garment: 'jean',
    fields: { name: 'Jean 501 coupe droite', brand: "Levi's", size: 'W32 L32', color: 'Bleu', condition: 'Bon état' },
    sizeVisible: true,
    defects: ['Usure légère au bas des jambes', 'Petite décoloration près de la poche arrière'],
    listing: {
      title: "Jean Levi's 501 vintage bleu délavé – W32 L32",
      description: [
        "Le grand classique : jean Levi's 501 coupe droite, bleu délavé à l'effet vintage. Toile épaisse et solide.",
        '',
        '✨ État : Bon état',
        '📏 Taille : W32 L32',
        '🎨 Couleur : Bleu',
        '',
        '⚠️ Défauts visibles : usure légère au bas des jambes, petite décoloration près de la poche arrière (voir photos détail).',
        '',
        'Envoi soigné sous 24–48 h. Je fais un prix pour un lot 😊',
      ].join('\n'),
      keywords: ["levi's", '501', 'jean droit', 'vintage', 'denim', 'bleu délavé', 'W32'],
    },
    estimate: {
      recommended: 30,
      quick: 24,
      max: 38,
      explanation:
        "Le 501 reste très demandé. En bon état avec une usure légère, il se vend vite autour de 30 €.",
    },
  },
  {
    garment: 'robe',
    fields: { name: 'Robe midi fleurie', brand: 'Zara', size: '', color: 'Vert', condition: 'Très bon état' },
    sizeVisible: false,
    defects: [],
    listing: {
      title: 'Robe midi fleurie Zara – parfaite pour les beaux jours 🌸',
      description: [
        'Robe midi Zara à motif fleuri sur fond vert, tissu fluide et léger, manches courtes. Idéale pour le printemps et l’été.',
        '',
        '✨ État : Très bon état',
        '🎨 Couleur : Vert à fleurs',
        '',
        'Aucun défaut visible sur les photos.',
        '',
        'Envoi rapide et soigné sous 24–48 h.',
      ].join('\n'),
      keywords: ['zara', 'robe midi', 'fleurie', 'robe été', 'vert', 'fluide'],
    },
    estimate: {
      recommended: 18,
      quick: 14,
      max: 24,
      explanation:
        'Les robes Zara en très bon état se vendent souvent entre 14 et 24 €. Les motifs fleuris partent mieux au printemps.',
    },
  },
];

let demoIndex = 0;

/** Analyse les photos d'un article. MODE DÉMO : renvoie un exemple après un court délai. */
export async function analyzePhotos(photoUris: string[]): Promise<AiResult> {
  void photoUris; // la vraie IA utilisera ces photos
  await new Promise((r) => setTimeout(r, 1600));
  const result = DEMO_RESULTS[demoIndex % DEMO_RESULTS.length];
  demoIndex += 1;
  return result;
}

/** Annonce générée à partir d'un formulaire rempli à la main (modèle local, sans IA). */
export function buildListing(f: ListingFields): Listing {
  const name = f.name.trim();
  const brand = f.brand.trim();
  const size = f.size.trim();
  const color = f.color.trim();

  const title = [name, brand, color.toLowerCase(), size && `taille ${size}`].filter(Boolean).join(' – ');

  const lines = [
    `${name}${brand ? ` de la marque ${brand}` : ''}, en ${f.condition.toLowerCase()}.`,
    '',
    `✨ État : ${f.condition}`,
    size ? `📏 Taille : ${size}` : null,
    color ? `🎨 Couleur : ${color}` : null,
    brand ? `🏷️ Marque : ${brand}` : null,
    '',
    'Pièce lavée et prête à porter, envoyée soigneusement pliée sous 24–48 h.',
    "N'hésite pas si tu as une question ou pour un lot, je fais un petit prix 😊",
  ].filter((l): l is string => l !== null);

  const keywords = [name.split(' ')[0]?.toLowerCase(), brand.toLowerCase(), color.toLowerCase(), 'seconde main', 'mode'].filter(
    (k): k is string => !!k,
  );

  return { title, description: lines.join('\n'), keywords };
}

const PREMIUM = ['ralph lauren', 'sézane', 'carhartt', 'the north face', "levi's", 'patagonia', 'longchamp'];
const SPORT = ['nike', 'adidas', 'new balance', 'champion'];
const FAST = ['zara', 'h&m', 'mango', 'kiabi', 'uniqlo', 'bershka', 'pull&bear', 'primark', 'shein'];

const CONDITION_FACTOR: Record<string, number> = {
  'Neuf avec étiquette': 1.3,
  'Neuf sans étiquette': 1.15,
  'Très bon état': 1,
  'Bon état': 0.8,
  Satisfaisant: 0.6,
};

/** Estimation simple du prix pour une annonce saisie à la main (repères de démo). */
export function estimatePrice(f: ListingFields): PriceEstimate {
  const b = f.brand.trim().toLowerCase();
  const [base, tier] = PREMIUM.includes(b)
    ? [32, 'une marque recherchée']
    : SPORT.includes(b)
      ? [24, 'une marque de sport qui se revend bien']
      : FAST.includes(b)
        ? [12, 'une marque de grande distribution, avec beaucoup d’offres']
        : [15, 'une marque peu connue ou non précisée'];
  const factor = CONDITION_FACTOR[f.condition] ?? 1;
  const recommended = Math.max(3, Math.round(base * factor));
  return {
    recommended,
    quick: Math.max(2, Math.round(recommended * 0.8)),
    max: Math.round(recommended * 1.3),
    explanation: `Prix calculé à partir de la marque (${tier}) et de l’état (${f.condition.toLowerCase()}). Baisse vers la vente rapide si l’article ne part pas en une semaine.`,
  };
}

/** Texte complet à copier : titre, description et mots-clés. */
export function listingToText(l: Listing): string {
  const tags = l.keywords.map((k) => '#' + k.toLowerCase().replace(/[^a-z0-9àâçéèêëîïôûùüÿ]/g, '')).join(' ');
  return `${l.title}\n\n${l.description}\n\n${tags}`;
}

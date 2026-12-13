// Données d'exemple (mode démo). Rien n'est connecté à une plateforme externe.

export type GarmentType =
  | 'tshirt'
  | 'sweat'
  | 'jean'
  | 'veste'
  | 'robe'
  | 'baskets'
  | 'sac'
  | 'chemise'
  | 'jupe';

export type ItemStatus = 'en_stock' | 'brouillon' | 'reserve' | 'vendu';

export type Item = {
  id: string;
  name: string;
  brand: string;
  size: string;
  color: string;
  condition: string;
  garment: GarmentType;
  /** Couleur du vêtement sur la photo d'exemple */
  hue: string;
  /** Couleur du fond de la photo d'exemple */
  backdrop: string;
  purchasePrice: number;
  /** Prix d'achat pas encore renseigné (article ajouté depuis une photo) */
  purchaseUnknown?: boolean;
  price: number;
  /** Vraie photo de l'article (prise ou importée) */
  photoUri?: string;
  status: ItemStatus;
  addedAt: Date;
  soldAt?: Date;
  salePrice?: number;
};

export type ShipmentStatus = 'a_expedier' | 'en_cours' | 'livre' | 'incident';

export type Shipment = {
  id: string;
  itemId: string;
  buyer: string;
  carrier: string;
  tracking: string;
  status: ShipmentStatus;
  updatedAt: Date;
  note: string;
};

const DAY = 24 * 60 * 60 * 1000;

/** Minuit local d'aujourd'hui, pour que les dates d'exemple restent récentes. */
export function startOfToday(): Date {
  const d = new Date();
  d.setHours(0, 0, 0, 0);
  return d;
}

const daysAgo = (n: number, hour = 12) => {
  const d = new Date(startOfToday().getTime() - n * DAY);
  d.setHours(hour);
  return d;
};

type Seed = Omit<Item, 'addedAt' | 'soldAt'> & { addedDaysAgo: number; soldDaysAgo?: number };

const seeds: Seed[] = [
  // Vendus
  { id: 'a1', name: 'Sweat à capuche', brand: 'Nike', size: 'M', color: 'Gris chiné', condition: 'Très bon état', garment: 'sweat', hue: '#9CA3AF', backdrop: '#EEF0F4', purchasePrice: 8, price: 28, salePrice: 26, status: 'vendu', addedDaysAgo: 20, soldDaysAgo: 0 },
  { id: 'a2', name: 'Jean droit 501', brand: "Levi's", size: 'W30 L32', color: 'Bleu brut', condition: 'Bon état', garment: 'jean', hue: '#3B5B8C', backdrop: '#E3ECF7', purchasePrice: 6, price: 32, salePrice: 30, status: 'vendu', addedDaysAgo: 25, soldDaysAgo: 1 },
  { id: 'a3', name: 'Robe midi fleurie', brand: 'Sézane', size: '38', color: 'Écru', condition: 'Très bon état', garment: 'robe', hue: '#E9C46A', backdrop: '#FBF3DF', purchasePrice: 15, price: 55, salePrice: 50, status: 'vendu', addedDaysAgo: 30, soldDaysAgo: 2 },
  { id: 'a4', name: 'Baskets Stan Smith', brand: 'Adidas', size: '42', color: 'Blanc / vert', condition: 'Bon état', garment: 'baskets', hue: '#F8FAFC', backdrop: '#DDEFE3', purchasePrice: 12, price: 40, salePrice: 38, status: 'vendu', addedDaysAgo: 18, soldDaysAgo: 4 },
  { id: 'a5', name: 'Veste en jean', brand: 'Zara', size: 'S', color: 'Bleu clair', condition: 'Très bon état', garment: 'veste', hue: '#7FA7D6', backdrop: '#E6EEF9', purchasePrice: 7, price: 25, salePrice: 22, status: 'vendu', addedDaysAgo: 35, soldDaysAgo: 9 },
  { id: 'a6', name: 'T-shirt logo vintage', brand: 'Champion', size: 'L', color: 'Bordeaux', condition: 'Bon état', garment: 'tshirt', hue: '#8B2E3C', backdrop: '#F6E4E7', purchasePrice: 3, price: 15, salePrice: 14, status: 'vendu', addedDaysAgo: 40, soldDaysAgo: 13 },
  { id: 'a7', name: 'Chemise oxford', brand: 'Ralph Lauren', size: 'M', color: 'Bleu ciel', condition: 'Très bon état', garment: 'chemise', hue: '#A5C8EC', backdrop: '#EAF2FB', purchasePrice: 9, price: 35, salePrice: 32, status: 'vendu', addedDaysAgo: 45, soldDaysAgo: 19 },
  { id: 'a8', name: 'Sac bandoulière cuir', brand: 'Longchamp', size: 'Unique', color: 'Camel', condition: 'Bon état', garment: 'sac', hue: '#B7793F', backdrop: '#F6EBDD', purchasePrice: 25, price: 85, salePrice: 78, status: 'vendu', addedDaysAgo: 50, soldDaysAgo: 26 },
  { id: 'a9', name: 'Jupe plissée', brand: 'Mango', size: '36', color: 'Vert sapin', condition: 'Neuf avec étiquette', garment: 'jupe', hue: '#2F6B4F', backdrop: '#E1F0E8', purchasePrice: 10, price: 30, salePrice: 28, status: 'vendu', addedDaysAgo: 60, soldDaysAgo: 38 },
  { id: 'a10', name: 'Hoodie oversize', brand: 'Carhartt', size: 'L', color: 'Marron', condition: 'Très bon état', garment: 'sweat', hue: '#7A5236', backdrop: '#F2E8DF', purchasePrice: 14, price: 45, salePrice: 42, status: 'vendu', addedDaysAgo: 70, soldDaysAgo: 52 },
  { id: 'a11', name: 'Doudoune légère', brand: 'Uniqlo', size: 'M', color: 'Noir', condition: 'Bon état', garment: 'veste', hue: '#27272A', backdrop: '#ECECEF', purchasePrice: 11, price: 35, salePrice: 33, status: 'vendu', addedDaysAgo: 85, soldDaysAgo: 67 },
  { id: 'a12', name: 'Baskets 550', brand: 'New Balance', size: '40', color: 'Blanc / gris', condition: 'Très bon état', garment: 'baskets', hue: '#E5E7EB', backdrop: '#E7EAF3', purchasePrice: 30, price: 75, salePrice: 70, status: 'vendu', addedDaysAgo: 95, soldDaysAgo: 81 },

  // Réservés
  { id: 'b1', name: 'Trench beige', brand: 'Mango', size: 'M', color: 'Beige', condition: 'Très bon état', garment: 'veste', hue: '#C9A97A', backdrop: '#F7EFE3', purchasePrice: 18, price: 49, status: 'reserve', addedDaysAgo: 8 },
  { id: 'b2', name: 'Pull col rond', brand: 'COS', size: 'S', color: 'Bleu marine', condition: 'Bon état', garment: 'sweat', hue: '#1E3A5F', backdrop: '#E2E9F3', purchasePrice: 9, price: 29, status: 'reserve', addedDaysAgo: 11 },

  // En stock
  { id: 'c1', name: 'Jean mom', brand: 'Bershka', size: '38', color: 'Bleu délavé', condition: 'Très bon état', garment: 'jean', hue: '#6E8FB8', backdrop: '#E5ECF6', purchasePrice: 5, price: 20, status: 'en_stock', addedDaysAgo: 3 },
  { id: 'c2', name: 'Robe pull côtelée', brand: '& Other Stories', size: 'M', color: 'Terracotta', condition: 'Neuf sans étiquette', garment: 'robe', hue: '#C2643E', backdrop: '#F8E6DD', purchasePrice: 16, price: 45, status: 'en_stock', addedDaysAgo: 5 },
  { id: 'c3', name: 'T-shirt basique', brand: 'Arket', size: 'M', color: 'Blanc', condition: 'Bon état', garment: 'tshirt', hue: '#FFFFFF', backdrop: '#E9E6F2', purchasePrice: 2, price: 10, status: 'en_stock', addedDaysAgo: 6 },
  { id: 'c4', name: 'Veste teddy', brand: 'Pull&Bear', size: 'S', color: 'Crème', condition: 'Très bon état', garment: 'veste', hue: '#EDE3D1', backdrop: '#EFE9F7', purchasePrice: 12, price: 34, status: 'en_stock', addedDaysAgo: 9 },
  { id: 'c5', name: 'Chemise en lin', brand: 'Massimo Dutti', size: 'L', color: 'Vert sauge', condition: 'Très bon état', garment: 'chemise', hue: '#9CB59A', backdrop: '#E8F1E7', purchasePrice: 10, price: 30, status: 'en_stock', addedDaysAgo: 12 },
  { id: 'c6', name: 'Sac cabas toile', brand: 'Sézane', size: 'Unique', color: 'Écru', condition: 'Bon état', garment: 'sac', hue: '#E8DCC4', backdrop: '#F4EEF9', purchasePrice: 14, price: 38, status: 'en_stock', addedDaysAgo: 15 },
  { id: 'c7', name: 'Jupe en jean', brand: "Levi's", size: '36', color: 'Bleu', condition: 'Très bon état', garment: 'jupe', hue: '#4A6FA5', backdrop: '#E3EBF7', purchasePrice: 6, price: 22, status: 'en_stock', addedDaysAgo: 21 },

  // Brouillons
  { id: 'd1', name: 'Sweat col zippé', brand: 'Patagonia', size: 'M', color: 'Vert olive', condition: 'Bon état', garment: 'sweat', hue: '#6B7340', backdrop: '#EEF0E1', purchasePrice: 20, price: 0, status: 'brouillon', addedDaysAgo: 1 },
  { id: 'd2', name: 'Baskets Air Force 1', brand: 'Nike', size: '41', color: 'Blanc', condition: 'Satisfaisant', garment: 'baskets', hue: '#FFFFFF', backdrop: '#E6E1F3', purchasePrice: 15, price: 0, status: 'brouillon', addedDaysAgo: 1 },
  { id: 'd3', name: 'T-shirt rayé', brand: 'Petit Bateau', size: 'S', color: 'Marine / blanc', condition: 'Très bon état', garment: 'tshirt', hue: '#24396B', backdrop: '#E4E9F4', purchasePrice: 4, price: 0, status: 'brouillon', addedDaysAgo: 2 },
];

export function buildDemoItems(): Item[] {
  return seeds.map(({ addedDaysAgo, soldDaysAgo, ...rest }) => ({
    ...rest,
    addedAt: daysAgo(addedDaysAgo, 10),
    soldAt: soldDaysAgo === undefined ? undefined : daysAgo(soldDaysAgo, 18),
  }));
}

export const demoShipments: Shipment[] = [
  { id: 's1', itemId: 'a1', buyer: 'lea_m', carrier: 'Mondial Relay', tracking: 'MR 2841 9930 12', status: 'a_expedier', updatedAt: daysAgo(0, 18), note: 'À déposer avant demain' },
  { id: 's2', itemId: 'a2', buyer: 'thomas.v', carrier: 'Colissimo', tracking: '6A 1928 3746 501', status: 'a_expedier', updatedAt: daysAgo(1, 18), note: 'Bordereau prêt' },
  { id: 's3', itemId: 'a3', buyer: 'camille_dress', carrier: 'Relais Colis', tracking: 'RC 7781 0045 33', status: 'en_cours', updatedAt: daysAgo(1, 9), note: 'Déposé en point relais' },
  { id: 's4', itemId: 'a4', buyer: 'yanis92', carrier: 'Mondial Relay', tracking: 'MR 2840 1172 85', status: 'en_cours', updatedAt: daysAgo(2, 15), note: 'En transit' },
  { id: 's5', itemId: 'a5', buyer: 'ines.lb', carrier: 'Chronopost', tracking: 'XC 4410 2287 6FR', status: 'incident', updatedAt: daysAgo(3, 11), note: 'Colis signalé endommagé' },
  { id: 's6', itemId: 'a6', buyer: 'hugo_vtg', carrier: 'Colissimo', tracking: '6A 1927 0091 344', status: 'livre', updatedAt: daysAgo(10, 14), note: 'Livré en boîte aux lettres' },
  { id: 's7', itemId: 'a7', buyer: 'marie.d', carrier: 'Mondial Relay', tracking: 'MR 2835 6614 07', status: 'livre', updatedAt: daysAgo(16, 16), note: 'Récupéré en point relais' },
  { id: 's8', itemId: 'a8', buyer: 'sarah_k', carrier: 'Colissimo', tracking: '6A 1921 5530 812', status: 'livre', updatedAt: daysAgo(23, 10), note: 'Remis en main propre' },
  { id: 's9', itemId: 'a9', buyer: 'julie.p', carrier: 'Relais Colis', tracking: 'RC 7702 8813 90', status: 'livre', updatedAt: daysAgo(35, 12), note: 'Récupéré en point relais' },
  { id: 's10', itemId: 'a10', buyer: 'nico_street', carrier: 'Mondial Relay', tracking: 'MR 2810 4478 21', status: 'livre', updatedAt: daysAgo(49, 17), note: 'Récupéré en point relais' },
];

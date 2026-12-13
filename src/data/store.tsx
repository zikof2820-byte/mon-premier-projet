import { createContext, useContext, useState, type ReactNode } from 'react';
import type { AiResult } from './ai';
import { buildDemoItems, demoShipments, type Item, type Shipment } from './demo';

/** Résultat d'une « annonce en photo », transmis de l'écran Coach photo à l'écran Annonces. */
export type PhotoDraft = {
  id: string;
  photos: string[];
  result: AiResult;
  itemId: string;
};

type Store = {
  items: Item[];
  shipments: Shipment[];
  addItem: (item: Item) => void;
  photoDraft: PhotoDraft | null;
  setPhotoDraft: (draft: PhotoDraft | null) => void;
};

const StoreContext = createContext<Store | null>(null);

export function StoreProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<Item[]>(buildDemoItems);
  const [photoDraft, setPhotoDraft] = useState<PhotoDraft | null>(null);
  const addItem = (item: Item) => setItems((prev) => [item, ...prev]);
  return (
    <StoreContext.Provider value={{ items, shipments: demoShipments, addItem, photoDraft, setPhotoDraft }}>
      {children}
    </StoreContext.Provider>
  );
}

export function useStore() {
  const ctx = useContext(StoreContext);
  if (!ctx) throw new Error('useStore doit être utilisé dans StoreProvider');
  return ctx;
}

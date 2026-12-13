import { createContext, useContext, useState, type ReactNode } from 'react';
import { buildDemoItems, demoShipments, type Item, type Shipment } from './demo';

type Store = {
  items: Item[];
  shipments: Shipment[];
  addItem: (item: Item) => void;
};

const StoreContext = createContext<Store | null>(null);

export function StoreProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<Item[]>(buildDemoItems);
  const addItem = (item: Item) => setItems((prev) => [item, ...prev]);
  return (
    <StoreContext.Provider value={{ items, shipments: demoShipments, addItem }}>
      {children}
    </StoreContext.Provider>
  );
}

export function useStore() {
  const ctx = useContext(StoreContext);
  if (!ctx) throw new Error('useStore doit être utilisé dans StoreProvider');
  return ctx;
}

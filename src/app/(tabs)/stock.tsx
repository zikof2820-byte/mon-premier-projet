import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import { KeyboardAvoidingView, Modal, Platform, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { GarmentPhoto } from '@/components/GarmentPhoto';
import { ItemThumb } from '@/components/ItemThumb';
import { Badge, Card, Chip, ChipRow, Field, PrimaryButton, Screen } from '@/components/ui';
import { BRANDS, COLORS, GARMENT_TYPES, NO_BRAND, OTHER, hueForColor } from '@/data/catalog';
import type { GarmentType, Item, ItemStatus } from '@/data/demo';
import { ITEM_STATUS } from '@/data/labels';
import { useStore } from '@/data/store';
import { colors, euro, radius } from '@/theme';

type Filter = 'tous' | ItemStatus;

const FILTERS: { key: Filter; label: string }[] = [
  { key: 'tous', label: 'Tous' },
  { key: 'en_stock', label: 'En stock' },
  { key: 'brouillon', label: 'Brouillon' },
  { key: 'reserve', label: 'Réservé' },
  { key: 'vendu', label: 'Vendu' },
];

// Filtre « Tous » : En stock, puis Brouillon, Réservé, et enfin Vendu.
const ORDER: ItemStatus[] = ['en_stock', 'brouillon', 'reserve', 'vendu'];

export default function StockScreen() {
  const { items } = useStore();
  const [filter, setFilter] = useState<Filter>('tous');
  const [adding, setAdding] = useState(false);

  const visible = (filter === 'tous' ? items : items.filter((i) => i.status === filter))
    .slice()
    .sort((a, b) => ORDER.indexOf(a.status) - ORDER.indexOf(b.status));
  const count = (f: Filter) => (f === 'tous' ? items.length : items.filter((i) => i.status === f).length);

  return (
    <>
      <Screen title="Mon stock">
        <PrimaryButton label="Ajouter un article" icon="add-circle" onPress={() => setAdding(true)} />

        <ChipRow>
          {FILTERS.map((f) => (
            <Chip key={f.key} label={f.label} count={count(f.key)} active={filter === f.key} onPress={() => setFilter(f.key)} />
          ))}
        </ChipRow>

        {visible.length === 0 ? (
          <Text style={styles.empty}>Aucun article dans cette catégorie.</Text>
        ) : (
          visible.map((item) => <ItemRow key={item.id} item={item} />)
        )}
      </Screen>
      <AddItemModal visible={adding} onClose={() => setAdding(false)} />
    </>
  );
}

function ItemRow({ item }: { item: Item }) {
  const st = ITEM_STATUS[item.status];
  const price = item.status === 'vendu' ? item.salePrice : item.price;
  return (
    <Card style={styles.row}>
      <ItemThumb item={item} size={72} radius={14} />
      <View style={{ flex: 1, gap: 3 }}>
        <Text style={styles.name} numberOfLines={1}>
          {item.name}
        </Text>
        <Text style={styles.meta} numberOfLines={1}>
          {item.brand} · {item.size} · {item.color}
        </Text>
        <Badge label={st.label} color={st.color} bg={st.bg} />
      </View>
      <View style={{ alignItems: 'flex-end', gap: 2 }}>
        <Text style={styles.price}>{price ? euro(price) : '—'}</Text>
        <Text style={styles.meta}>{item.purchaseUnknown ? 'achat à compléter' : `achat ${euro(item.purchasePrice)}`}</Text>
      </View>
    </Card>
  );
}

/** Lit un prix saisi. Renvoie null si le champ est vide ou invalide. */
const parsePrice = (s: string): number | null => {
  if (!s.trim()) return null;
  const n = Number(s.replace(',', '.').trim());
  return Number.isFinite(n) && n >= 0 ? Math.round(n * 100) / 100 : null;
};

function AddItemModal({ visible, onClose }: { visible: boolean; onClose: () => void }) {
  const { addItem } = useStore();
  const insets = useSafeAreaInsets();
  const [name, setName] = useState('');
  const [brand, setBrand] = useState('');
  const [otherBrand, setOtherBrand] = useState('');
  const [color, setColor] = useState('');
  const [otherColor, setOtherColor] = useState('');
  const [size, setSize] = useState('');
  const [type, setType] = useState<GarmentType>('tshirt');
  const [buy, setBuy] = useState('');
  const [sell, setSell] = useState('');
  const [free, setFree] = useState(false);

  const reset = () => {
    setName('');
    setBrand('');
    setOtherBrand('');
    setColor('');
    setOtherColor('');
    setSize('');
    setType('tshirt');
    setBuy('');
    setSell('');
    setFree(false);
  };

  const close = () => {
    reset();
    onClose();
  };

  const finalBrand = brand === OTHER ? otherBrand.trim() : brand;
  const finalColor = color === OTHER ? otherColor.trim() : color;
  const buyValue = free ? 0 : parsePrice(buy);
  const sellValue = parsePrice(sell);

  // Prix d'achat : obligatoire, 0 € accepté uniquement si « Article gratuit / déjà à moi » est coché.
  // Prix de vente : obligatoire et supérieur à 0 €.
  const errors: string[] = [];
  if (!name.trim()) errors.push('le nom');
  if (buyValue === null || (!free && buyValue === 0)) errors.push("le prix d'achat");
  if (sellValue === null || sellValue === 0) errors.push('le prix de vente');

  const save = () => {
    if (errors.length > 0) return;
    const t = GARMENT_TYPES.find((x) => x.key === type)!;
    addItem({
      id: `n${Date.now()}`,
      name: name.trim(),
      brand: finalBrand || NO_BRAND,
      size: size.trim() || '—',
      color: finalColor || '—',
      condition: 'Très bon état',
      garment: type,
      hue: finalColor ? hueForColor(finalColor) : '#94A3B8',
      backdrop: t.backdrop,
      purchasePrice: buyValue ?? 0,
      price: sellValue ?? 0,
      status: 'en_stock',
      addedAt: new Date(),
    });
    close();
  };

  return (
    <Modal visible={visible} animationType="slide" presentationStyle="pageSheet" onRequestClose={close}>
      <KeyboardAvoidingView style={{ flex: 1, backgroundColor: colors.bg }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <View style={[styles.modalHeader, { paddingTop: Platform.OS === 'ios' ? 16 : insets.top + 12 }]}>
          <Text style={styles.modalTitle}>Nouvel article</Text>
          <Pressable onPress={close} hitSlop={10} accessibilityLabel="Fermer">
            <Ionicons name="close-circle" size={30} color={colors.textMuted} />
          </Pressable>
        </View>
        <ScrollView
          contentContainerStyle={[styles.form, { paddingBottom: insets.bottom + 48 }]}
          keyboardShouldPersistTaps="handled"
        >
          <View style={{ alignItems: 'center' }}>
            <GarmentPhoto
              garment={type}
              hue={finalColor ? hueForColor(finalColor) : '#94A3B8'}
              backdrop={GARMENT_TYPES.find((x) => x.key === type)!.backdrop}
              size={96}
              radius={20}
            />
          </View>
          <Field label="Nom de l'article *" value={name} onChange={setName} placeholder="Ex. Pull col roulé" />

          <Text style={styles.label}>Type</Text>
          <View style={styles.wrap}>
            {GARMENT_TYPES.map((t) => (
              <Chip key={t.key} label={t.label} active={type === t.key} onPress={() => setType(t.key)} />
            ))}
          </View>

          <Text style={styles.label}>Marque</Text>
          <View style={styles.wrap}>
            {BRANDS.map((b) => (
              <Chip key={b} label={b} active={brand === b} onPress={() => setBrand(b)} />
            ))}
          </View>
          {brand === OTHER && <Field label="Quelle marque ?" value={otherBrand} onChange={setOtherBrand} placeholder="Ex. Petit Bateau" />}

          <Text style={styles.label}>Couleur</Text>
          <View style={styles.wrap}>
            {COLORS.map((c) => (
              <Pressable
                key={c.name}
                accessibilityRole="button"
                accessibilityState={{ selected: color === c.name }}
                onPress={() => setColor(c.name)}
                style={[styles.colorChip, color === c.name && styles.colorChipActive]}
              >
                {c.name !== OTHER && <View style={[styles.swatch, { backgroundColor: c.hex }]} />}
                <Text style={[styles.colorText, color === c.name && { color: '#FFFFFF' }]}>{c.name}</Text>
              </Pressable>
            ))}
          </View>
          {color === OTHER && <Field label="Quelle couleur ?" value={otherColor} onChange={setOtherColor} placeholder="Ex. Kaki" />}

          <Field label="Taille" value={size} onChange={setSize} placeholder="Ex. M, 38, W30" />

          <View style={{ flexDirection: 'row', gap: 12 }}>
            <View style={{ flex: 1, opacity: free ? 0.45 : 1 }} pointerEvents={free ? 'none' : 'auto'}>
              <Field label="Prix d'achat (€) *" value={free ? '0' : buy} onChange={setBuy} placeholder="Ex. 8" numeric />
            </View>
            <View style={{ flex: 1 }}>
              <Field label="Prix de vente (€) *" value={sell} onChange={setSell} placeholder="Ex. 25" numeric />
            </View>
          </View>

          <Pressable
            accessibilityRole="checkbox"
            accessibilityState={{ checked: free }}
            onPress={() => setFree((f) => !f)}
            style={styles.checkRow}
          >
            <View style={[styles.checkbox, free && styles.checkboxOn]}>
              {free && <Ionicons name="checkmark" size={16} color="#FFFFFF" />}
            </View>
            <Text style={styles.checkText}>Article gratuit / déjà à moi (prix d’achat 0 €)</Text>
          </Pressable>

          <PrimaryButton label="Enregistrer" icon="checkmark" onPress={save} disabled={errors.length > 0} />
          {errors.length > 0 && <Text style={styles.help}>À compléter : {errors.join(', ')}.</Text>}
        </ScrollView>
      </KeyboardAvoidingView>
    </Modal>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, padding: 12 },
  name: { fontSize: 16, fontWeight: '700', color: colors.text },
  meta: { fontSize: 13, color: colors.textMuted },
  price: { fontSize: 16, fontWeight: '800', color: colors.text },
  empty: { textAlign: 'center', color: colors.textMuted, paddingVertical: 32 },
  modalHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 20,
    paddingBottom: 8,
  },
  modalTitle: { fontSize: 22, fontWeight: '800', color: colors.text },
  form: { padding: 20, gap: 14 },
  label: { fontSize: 14, fontWeight: '600', color: colors.text },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  help: { fontSize: 13, color: colors.textMuted, textAlign: 'center' },
  colorChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: radius.pill,
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
  },
  colorChipActive: { backgroundColor: colors.primary, borderColor: colors.primary },
  swatch: { width: 14, height: 14, borderRadius: 7, borderWidth: 1, borderColor: 'rgba(30,21,51,0.2)' },
  colorText: { fontSize: 14, fontWeight: '600', color: colors.textMuted },
  checkRow: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: 4 },
  checkbox: {
    width: 24,
    height: 24,
    borderRadius: 7,
    borderWidth: 2,
    borderColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.card,
  },
  checkboxOn: { backgroundColor: colors.primary },
  checkText: { flex: 1, fontSize: 14, color: colors.text },
});

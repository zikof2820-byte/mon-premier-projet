import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import { KeyboardAvoidingView, Modal, Platform, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { GarmentPhoto } from '@/components/GarmentPhoto';
import { Badge, Card, Chip, ChipRow, Field, PrimaryButton, Screen } from '@/components/ui';
import type { GarmentType, Item, ItemStatus } from '@/data/demo';
import { ITEM_STATUS } from '@/data/labels';
import { useStore } from '@/data/store';
import { colors, euro } from '@/theme';

type Filter = 'tous' | ItemStatus;

const FILTERS: { key: Filter; label: string }[] = [
  { key: 'tous', label: 'Tous' },
  { key: 'en_stock', label: 'En stock' },
  { key: 'brouillon', label: 'Brouillon' },
  { key: 'reserve', label: 'Réservé' },
  { key: 'vendu', label: 'Vendu' },
];

export default function StockScreen() {
  const { items } = useStore();
  const [filter, setFilter] = useState<Filter>('tous');
  const [adding, setAdding] = useState(false);

  const ORDER: ItemStatus[] = ['en_stock', 'reserve', 'brouillon', 'vendu'];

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
      <GarmentPhoto garment={item.garment} hue={item.hue} backdrop={item.backdrop} size={72} radius={14} />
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
        <Text style={styles.meta}>achat {euro(item.purchasePrice)}</Text>
      </View>
    </Card>
  );
}

const TYPES: { key: GarmentType; label: string; hue: string; backdrop: string }[] = [
  { key: 'tshirt', label: 'T-shirt', hue: '#8B5CF6', backdrop: '#EDE6FD' },
  { key: 'sweat', label: 'Pull / sweat', hue: '#64748B', backdrop: '#EEF0F4' },
  { key: 'chemise', label: 'Chemise', hue: '#93C5FD', backdrop: '#EAF2FB' },
  { key: 'veste', label: 'Veste', hue: '#1F2937', backdrop: '#ECECEF' },
  { key: 'jean', label: 'Pantalon', hue: '#3B5B8C', backdrop: '#E3ECF7' },
  { key: 'robe', label: 'Robe', hue: '#EC4899', backdrop: '#FCE7F3' },
  { key: 'jupe', label: 'Jupe', hue: '#059669', backdrop: '#E1F0E8' },
  { key: 'baskets', label: 'Chaussures', hue: '#FFFFFF', backdrop: '#E6E1F3' },
  { key: 'sac', label: 'Sac', hue: '#B7793F', backdrop: '#F6EBDD' },
];

const toNumber = (s: string) => {
  const n = parseFloat(s.replace(',', '.'));
  return Number.isFinite(n) && n >= 0 ? n : 0;
};

function AddItemModal({ visible, onClose }: { visible: boolean; onClose: () => void }) {
  const { addItem } = useStore();
  const insets = useSafeAreaInsets();
  const [name, setName] = useState('');
  const [brand, setBrand] = useState('');
  const [size, setSize] = useState('');
  const [type, setType] = useState<GarmentType>('tshirt');
  const [buy, setBuy] = useState('');
  const [sell, setSell] = useState('');

  const reset = () => {
    setName('');
    setBrand('');
    setSize('');
    setType('tshirt');
    setBuy('');
    setSell('');
  };

  const save = () => {
    const t = TYPES.find((x) => x.key === type)!;
    const price = toNumber(sell);
    addItem({
      id: `n${Date.now()}`,
      name: name.trim(),
      brand: brand.trim() || 'Sans marque',
      size: size.trim() || '—',
      color: '—',
      condition: 'Très bon état',
      garment: type,
      hue: t.hue,
      backdrop: t.backdrop,
      purchasePrice: toNumber(buy),
      price,
      status: price > 0 ? 'en_stock' : 'brouillon',
      addedAt: new Date(),
    });
    reset();
    onClose();
  };

  const current = TYPES.find((x) => x.key === type)!;

  return (
    <Modal visible={visible} animationType="slide" presentationStyle="pageSheet" onRequestClose={onClose}>
      <KeyboardAvoidingView style={{ flex: 1, backgroundColor: colors.bg }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <View style={[styles.modalHeader, { paddingTop: Platform.OS === 'ios' ? 16 : insets.top + 12 }]}>
          <Text style={styles.modalTitle}>Nouvel article</Text>
          <Pressable onPress={onClose} hitSlop={10} accessibilityLabel="Fermer">
            <Ionicons name="close-circle" size={30} color={colors.textMuted} />
          </Pressable>
        </View>
        <ScrollView contentContainerStyle={styles.form} keyboardShouldPersistTaps="handled">
          <View style={{ alignItems: 'center' }}>
            <GarmentPhoto garment={type} hue={current.hue} backdrop={current.backdrop} size={96} radius={20} />
          </View>
          <Field label="Nom de l'article *" value={name} onChange={setName} placeholder="Ex. Pull col roulé" />
          <Field label="Marque" value={brand} onChange={setBrand} placeholder="Ex. Zara" />
          <Field label="Taille" value={size} onChange={setSize} placeholder="Ex. M, 38, W30" />
          <Text style={styles.label}>Type</Text>
          <View style={styles.wrap}>
            {TYPES.map((t) => (
              <Chip key={t.key} label={t.label} active={type === t.key} onPress={() => setType(t.key)} />
            ))}
          </View>
          <View style={{ flexDirection: 'row', gap: 12 }}>
            <View style={{ flex: 1 }}>
              <Field label="Prix d'achat (€)" value={buy} onChange={setBuy} placeholder="0" numeric />
            </View>
            <View style={{ flex: 1 }}>
              <Field label="Prix de vente (€)" value={sell} onChange={setSell} placeholder="0" numeric />
            </View>
          </View>
          <Text style={styles.help}>Sans prix de vente, l’article est enregistré en brouillon.</Text>
          <PrimaryButton label="Enregistrer" icon="checkmark" onPress={save} disabled={!name.trim()} />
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
  form: { padding: 20, gap: 14, paddingBottom: 48 },
  label: { fontSize: 14, fontWeight: '600', color: colors.text },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  help: { fontSize: 13, color: colors.textMuted },
});

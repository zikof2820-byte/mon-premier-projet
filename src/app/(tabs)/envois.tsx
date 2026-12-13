import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { GarmentPhoto } from '@/components/GarmentPhoto';
import { Badge, Card, Chip, ChipRow, Screen } from '@/components/ui';
import type { ShipmentStatus } from '@/data/demo';
import { SHIPMENT_STATUS } from '@/data/labels';
import { useStore } from '@/data/store';
import { colors } from '@/theme';

type Filter = 'tous' | ShipmentStatus;
const ORDER: ShipmentStatus[] = ['a_expedier', 'en_cours', 'livre', 'incident'];

export default function EnvoisScreen() {
  const { shipments, items } = useStore();
  const [filter, setFilter] = useState<Filter>('tous');

  const count = (s: ShipmentStatus) => shipments.filter((x) => x.status === s).length;
  const visible = shipments
    .filter((s) => filter === 'tous' || s.status === filter)
    .sort((a, b) => ORDER.indexOf(a.status) - ORDER.indexOf(b.status) || b.updatedAt.getTime() - a.updatedAt.getTime());

  return (
    <Screen title="Mes envois">
      <View style={styles.summary}>
        {ORDER.map((s) => {
          const st = SHIPMENT_STATUS[s];
          return (
            <View key={s} style={[styles.summaryTile, { backgroundColor: st.bg }]}>
              <Ionicons name={st.icon} size={18} color={st.color} />
              <Text style={[styles.summaryCount, { color: st.color }]}>{count(s)}</Text>
              <Text style={[styles.summaryLabel, { color: st.color }]} numberOfLines={1}>
                {st.label}
              </Text>
            </View>
          );
        })}
      </View>

      <ChipRow>
        <Chip label="Tous" count={shipments.length} active={filter === 'tous'} onPress={() => setFilter('tous')} />
        {ORDER.map((s) => (
          <Chip key={s} label={SHIPMENT_STATUS[s].label} count={count(s)} active={filter === s} onPress={() => setFilter(s)} />
        ))}
      </ChipRow>

      {visible.length === 0 && <Text style={styles.empty}>Aucun colis avec ce statut.</Text>}

      {visible.map((s) => {
        const item = items.find((i) => i.id === s.itemId);
        const st = SHIPMENT_STATUS[s.status];
        return (
          <Card key={s.id} style={styles.card}>
            <View style={styles.top}>
              {item && <GarmentPhoto garment={item.garment} hue={item.hue} backdrop={item.backdrop} size={56} radius={12} />}
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={styles.name} numberOfLines={1}>
                  {item?.name ?? 'Article'}
                </Text>
                <Text style={styles.meta}>pour @{s.buyer}</Text>
              </View>
              <Badge label={st.label} color={st.color} bg={st.bg} />
            </View>
            <View style={styles.details}>
              <Detail icon="business-outline" text={s.carrier} />
              <Detail icon="barcode-outline" text={s.tracking} />
              <Detail
                icon={st.icon}
                text={`${s.note} · ${s.updatedAt.toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' })}`}
                color={s.status === 'incident' ? colors.danger : undefined}
              />
            </View>
          </Card>
        );
      })}
    </Screen>
  );
}

function Detail({ icon, text, color }: { icon: keyof typeof Ionicons.glyphMap; text: string; color?: string }) {
  return (
    <View style={styles.detail}>
      <Ionicons name={icon} size={15} color={color ?? colors.textMuted} />
      <Text style={[styles.detailText, color ? { color, fontWeight: '600' } : null]}>{text}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  summary: { flexDirection: 'row', gap: 8 },
  summaryTile: { flex: 1, borderRadius: 16, paddingVertical: 12, paddingHorizontal: 8, alignItems: 'center', gap: 2 },
  summaryCount: { fontSize: 22, fontWeight: '800' },
  summaryLabel: { fontSize: 11, fontWeight: '700' },
  empty: { textAlign: 'center', color: colors.textMuted, paddingVertical: 32 },
  card: { gap: 12, padding: 14 },
  top: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  name: { fontSize: 16, fontWeight: '700', color: colors.text },
  meta: { fontSize: 13, color: colors.textMuted },
  details: { gap: 6, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: 10 },
  detail: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  detailText: { fontSize: 13, color: colors.textMuted, flex: 1 },
});

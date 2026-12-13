import { useMemo, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { DailyChart } from '@/components/DailyChart';
import { GarmentPhoto } from '@/components/GarmentPhoto';
import { Card, Chip, Screen } from '@/components/ui';
import { startOfToday } from '@/data/demo';
import { useStore } from '@/data/store';
import { colors, euro, radius } from '@/theme';

const PERIODS = [7, 30, 90] as const;
const DAY = 24 * 60 * 60 * 1000;

export default function AccueilScreen() {
  const { items } = useStore();
  const [period, setPeriod] = useState<(typeof PERIODS)[number]>(30);

  const { sales, revenue, margin, daily } = useMemo(() => {
    const today = startOfToday().getTime();
    const from = today - (period - 1) * DAY;
    const sales = items
      .filter((i) => i.status === 'vendu' && i.soldAt && i.soldAt.getTime() >= from)
      .sort((a, b) => b.soldAt!.getTime() - a.soldAt!.getTime());
    const revenue = sales.reduce((s, i) => s + (i.salePrice ?? 0), 0);
    const margin = revenue - sales.reduce((s, i) => s + i.purchasePrice, 0);
    const daily = Array.from({ length: period }, (_, k) => {
      const start = from + k * DAY;
      const value = sales
        .filter((i) => i.soldAt!.getTime() >= start && i.soldAt!.getTime() < start + DAY)
        .reduce((s, i) => s + (i.salePrice ?? 0), 0);
      return { date: new Date(start), value };
    });
    return { sales, revenue, margin, daily };
  }, [items, period]);

  return (
    <Screen title="Tableau de bord">
      <View style={styles.slogan}>
        <Text style={styles.sloganText}>
          ChatGPT écrit une annonce.{'\n'}
          <Text style={styles.sloganStrong}>Revendo gère ton business de revente.</Text>
        </Text>
        <Text style={styles.demo}>Mode démo · données d’exemple</Text>
      </View>

      <View style={styles.periods}>
        {PERIODS.map((p) => (
          <Chip key={p} label={`${p} jours`} active={period === p} onPress={() => setPeriod(p)} />
        ))}
      </View>

      <Card style={styles.hero}>
        <Text style={styles.heroLabel}>Chiffre d’affaires</Text>
        <Text style={styles.heroValue}>{euro(revenue)}</Text>
        <Text style={styles.heroSub}>sur les {period} derniers jours</Text>
      </Card>

      <View style={styles.statsRow}>
        <Card style={styles.stat}>
          <Text style={styles.statLabel}>Marge estimée</Text>
          <Text style={styles.statValue}>{euro(margin)}</Text>
          <Text style={styles.statSub}>
            {revenue > 0 ? `${Math.round((margin / revenue) * 100)} % du CA` : '—'}
          </Text>
        </Card>
        <Card style={styles.stat}>
          <Text style={styles.statLabel}>Articles vendus</Text>
          <Text style={styles.statValue}>{sales.length}</Text>
          <Text style={styles.statSub}>
            {sales.length > 0 ? `panier moyen ${euro(Math.round(revenue / sales.length))}` : '—'}
          </Text>
        </Card>
      </View>

      <Card>
        <Text style={styles.cardTitle}>Ventes par jour</Text>
        <DailyChart key={period} data={daily} />
      </Card>

      <Card>
        <Text style={styles.cardTitle}>Dernières ventes</Text>
        {sales.length === 0 ? (
          <Text style={styles.muted}>Aucune vente sur cette période.</Text>
        ) : (
          sales.slice(0, 5).map((i, idx) => (
            <View key={i.id} style={[styles.saleRow, idx > 0 && styles.saleBorder]}>
              <GarmentPhoto garment={i.garment} hue={i.hue} backdrop={i.backdrop} size={48} radius={12} />
              <View style={{ flex: 1 }}>
                <Text style={styles.saleName} numberOfLines={1}>
                  {i.name}
                </Text>
                <Text style={styles.muted}>
                  {i.brand} · {i.soldAt!.toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' })}
                </Text>
              </View>
              <View style={{ alignItems: 'flex-end' }}>
                <Text style={styles.salePrice}>{euro(i.salePrice ?? 0)}</Text>
                <Text style={styles.saleMargin}>+{euro((i.salePrice ?? 0) - i.purchasePrice)}</Text>
              </View>
            </View>
          ))
        )}
      </Card>
    </Screen>
  );
}

const styles = StyleSheet.create({
  slogan: { backgroundColor: colors.primarySoft, borderRadius: radius.lg, padding: 16, gap: 8 },
  sloganText: { fontSize: 15, color: colors.primaryDark, lineHeight: 21 },
  sloganStrong: { fontWeight: '800' },
  demo: { fontSize: 12, color: colors.primary, fontWeight: '600' },
  periods: { flexDirection: 'row', gap: 8 },
  hero: { backgroundColor: colors.primary },
  heroLabel: { color: '#E4D8FD', fontSize: 14, fontWeight: '600' },
  heroValue: { color: '#FFFFFF', fontSize: 38, fontWeight: '800', letterSpacing: -1, marginTop: 4 },
  heroSub: { color: '#E4D8FD', fontSize: 13, marginTop: 2 },
  statsRow: { flexDirection: 'row', gap: 12 },
  stat: { flex: 1 },
  statLabel: { fontSize: 13, color: colors.textMuted, fontWeight: '600' },
  statValue: { fontSize: 24, fontWeight: '800', color: colors.text, marginTop: 4 },
  statSub: { fontSize: 12, color: colors.textMuted, marginTop: 2 },
  cardTitle: { fontSize: 17, fontWeight: '700', color: colors.text, marginBottom: 8 },
  muted: { fontSize: 13, color: colors.textMuted },
  saleRow: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 10 },
  saleBorder: { borderTopWidth: 1, borderTopColor: colors.border },
  saleName: { fontSize: 15, fontWeight: '600', color: colors.text },
  salePrice: { fontSize: 15, fontWeight: '700', color: colors.text },
  saleMargin: { fontSize: 12, fontWeight: '600', color: colors.success },
});

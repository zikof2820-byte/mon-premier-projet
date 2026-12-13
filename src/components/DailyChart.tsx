import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import Svg, { Line, Path } from 'react-native-svg';
import { colors, euro } from '@/theme';

export type DayPoint = { date: Date; value: number };

const HEIGHT = 150;
const TOP = 10;

const fmtDay = (d: Date) => d.toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' });
const fmtDayLong = (d: Date) => d.toLocaleDateString('fr-FR', { weekday: 'short', day: 'numeric', month: 'short' });

/** Barre à extrémité haute arrondie (4px), ancrée sur la ligne de base. */
function barPath(x: number, w: number, top: number, base: number) {
  const r = Math.min(4, w / 2, base - top);
  return `M${x} ${base} V${top + r} Q${x} ${top} ${x + r} ${top} H${x + w - r} Q${x + w} ${top} ${x + w} ${top + r} V${base} Z`;
}

/** Graphique en barres : chiffre d'affaires par jour. Touche une barre pour voir le détail. */
export function DailyChart({ data }: { data: DayPoint[] }) {
  const [width, setWidth] = useState(0);
  const [selected, setSelected] = useState<number | null>(null);

  const max = Math.max(...data.map((d) => d.value), 1);
  // graduation « ronde » au-dessus du max
  const step = max <= 40 ? 10 : max <= 100 ? 25 : 50;
  const scaleMax = Math.ceil(max / step) * step;
  const base = HEIGHT - 1;
  const gap = data.length > 40 ? 1 : 2;
  const slot = width / data.length;
  const barW = Math.max(slot - gap, 1);

  const sel = selected !== null ? data[selected] : null;

  return (
    <View>
      <View style={styles.readout}>
        {sel ? (
          <Text style={styles.readoutText}>
            {fmtDayLong(sel.date)} · <Text style={styles.readoutValue}>{euro(sel.value)}</Text>
          </Text>
        ) : (
          <Text style={styles.hint}>Touche une barre pour voir le détail du jour</Text>
        )}
      </View>

      <View style={{ height: HEIGHT }} onLayout={(e) => setWidth(e.nativeEvent.layout.width)}>
        {width > 0 && (
          <Svg width={width} height={HEIGHT}>
            {[0.5, 1].map((f) => {
              const y = base - (base - TOP) * f;
              return (
                <Line key={f} x1={0} x2={width} y1={y} y2={y} stroke={colors.border} strokeWidth={1} strokeDasharray="3 4" />
              );
            })}
            <Line x1={0} x2={width} y1={base} y2={base} stroke={colors.border} strokeWidth={1} />
            {data.map((d, i) => {
              if (d.value <= 0) return null;
              const h = ((base - TOP) * d.value) / scaleMax;
              const x = i * slot + (slot - barW) / 2;
              const isSel = selected === i;
              return (
                <Path
                  key={i}
                  d={barPath(x, barW, base - h, base)}
                  fill={selected === null || isSel ? colors.primary : '#C9B6F5'}
                />
              );
            })}
          </Svg>
        )}
        {/* Zones tactiles plus grandes que les barres */}
        <View style={StyleSheet.absoluteFill}>
          <View style={{ flex: 1, flexDirection: 'row' }}>
            {data.map((d, i) => (
              <Pressable
                key={i}
                style={{ flex: 1 }}
                accessibilityLabel={`${fmtDayLong(d.date)} : ${euro(d.value)}`}
                onPress={() => setSelected((s) => (s === i ? null : i))}
              />
            ))}
          </View>
        </View>
        <Text style={[styles.gridLabel, { top: TOP - 7 }]}>{euro(scaleMax)}</Text>
      </View>

      <View style={styles.axis}>
        <Text style={styles.axisText}>{fmtDay(data[0].date)}</Text>
        <Text style={styles.axisText}>Aujourd’hui</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  readout: { height: 24, justifyContent: 'center', marginBottom: 6 },
  readoutText: { fontSize: 14, color: colors.textMuted, fontWeight: '600' },
  readoutValue: { color: colors.text, fontWeight: '800' },
  hint: { fontSize: 13, color: colors.textMuted },
  gridLabel: {
    position: 'absolute',
    left: 0,
    fontSize: 11,
    color: colors.textMuted,
    backgroundColor: colors.card,
    paddingRight: 4,
  },
  axis: { flexDirection: 'row', justifyContent: 'space-between', marginTop: 6 },
  axisText: { fontSize: 12, color: colors.textMuted },
});

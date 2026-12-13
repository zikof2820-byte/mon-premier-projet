import { StyleSheet, Text, View } from 'react-native';
import Svg, { Path, Rect } from 'react-native-svg';
import { colors } from '@/theme';

/** Logo Revendo : un « R » blanc arrondi sur fond violet, avec une flèche circulaire. */
export function LogoMark({ size = 36 }: { size?: number }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 100 100">
      <Rect x="0" y="0" width="100" height="100" rx="28" fill={colors.primary} />
      {/* R arrondi */}
      <Path
        d="M25 75 V25 H43 A12.5 12.5 0 0 1 43 50 H25 M41 50 L53 75"
        fill="none"
        stroke="#FFFFFF"
        strokeWidth={10}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {/* petite flèche circulaire : l'idée de revendre */}
      <Path
        d="M85 66 A11 11 0 1 1 74 55"
        fill="none"
        stroke="#FFFFFF"
        strokeWidth={5}
        strokeLinecap="round"
      />
      <Path
        d="M69 49.5 L75 55 L69 60.5"
        fill="none"
        stroke="#FFFFFF"
        strokeWidth={5}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </Svg>
  );
}

export function Wordmark() {
  return (
    <View style={styles.row}>
      <LogoMark size={34} />
      <Text style={styles.word}>
        revendo<Text style={styles.dot}>.</Text>
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  word: { fontSize: 24, fontWeight: '800', color: colors.text, letterSpacing: -0.6 },
  dot: { color: colors.primary },
});

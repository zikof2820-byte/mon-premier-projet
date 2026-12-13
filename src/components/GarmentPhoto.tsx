import Svg, { Circle, Line, Path, Rect } from 'react-native-svg';
import type { GarmentType } from '@/data/demo';

/**
 * Photo d'exemple illustrée d'un vêtement (mode démo).
 * Remplacée plus tard par les vraies photos de l'utilisateur.
 */
export function GarmentPhoto({
  garment,
  hue,
  backdrop,
  size = 64,
  radius = 14,
}: {
  garment: GarmentType;
  hue: string;
  backdrop: string;
  size?: number;
  radius?: number;
}) {
  const stroke = 'rgba(30,21,51,0.22)';
  const detail = 'rgba(30,21,51,0.18)';
  const r = (radius / size) * 100;
  const common = { fill: hue, stroke, strokeWidth: 1.5, strokeLinejoin: 'round' as const };

  return (
    <Svg width={size} height={size} viewBox="0 0 100 100">
      <Rect x="0" y="0" width="100" height="100" rx={r} fill={backdrop} />
      {/* ombre au sol */}
      <Rect x="22" y="86" width="56" height="4" rx="2" fill="rgba(30,21,51,0.06)" />
      {renderGarment(garment, common, detail)}
    </Svg>
  );
}

function renderGarment(
  garment: GarmentType,
  common: { fill: string; stroke: string; strokeWidth: number; strokeLinejoin: 'round' },
  detail: string,
) {
  switch (garment) {
    case 'tshirt':
      return (
        <Path
          {...common}
          d="M30 24 L42 19 Q50 27 58 19 L70 24 L83 38 L72 47 L68 43 L68 82 L32 82 L32 43 L28 47 L17 38 Z"
        />
      );
    case 'sweat':
      return (
        <>
          <Path
            {...common}
            d="M32 24 L43 19 Q50 27 57 19 L68 24 Q77 28 79 40 L83 76 L73 78 L68 48 L68 82 L32 82 L32 48 L27 78 L17 76 L21 40 Q23 28 32 24 Z"
          />
          <Path d="M40 62 L60 62 L58 74 L42 74 Z" fill="none" stroke={detail} strokeWidth={1.5} />
          <Line x1="32" y1="78" x2="68" y2="78" stroke={detail} strokeWidth={1.5} />
        </>
      );
    case 'veste':
      return (
        <>
          <Path
            {...common}
            d="M32 22 L43 18 L50 30 L57 18 L68 22 Q77 26 79 40 L83 78 L73 80 L68 48 L68 84 L32 84 L32 48 L27 80 L17 78 L21 40 Q23 26 32 22 Z"
          />
          <Line x1="50" y1="30" x2="50" y2="84" stroke={detail} strokeWidth={1.8} />
          <Path d="M43 18 L46 36 L50 30 L54 36 L57 18" fill="none" stroke={detail} strokeWidth={1.5} />
          <Circle cx="46" cy="50" r="1.6" fill={detail} />
          <Circle cx="46" cy="62" r="1.6" fill={detail} />
          <Circle cx="46" cy="74" r="1.6" fill={detail} />
        </>
      );
    case 'chemise':
      return (
        <>
          <Path
            {...common}
            d="M33 22 L44 18 L50 24 L56 18 L67 22 Q75 26 77 38 L81 76 L72 77 L67 46 L67 84 L33 84 L33 46 L28 77 L19 76 L23 38 Q25 26 33 22 Z"
          />
          <Path d="M44 18 L47 28 L50 24 L53 28 L56 18" fill="none" stroke={detail} strokeWidth={1.5} />
          <Line x1="50" y1="26" x2="50" y2="84" stroke={detail} strokeWidth={1.2} />
          <Circle cx="52.5" cy="38" r="1.3" fill={detail} />
          <Circle cx="52.5" cy="52" r="1.3" fill={detail} />
          <Circle cx="52.5" cy="66" r="1.3" fill={detail} />
        </>
      );
    case 'jean':
      return (
        <>
          <Path {...common} d="M31 16 L69 16 L73 84 L57 84 L50 40 L43 84 L27 84 Z" />
          <Line x1="31" y1="23" x2="69" y2="23" stroke={detail} strokeWidth={1.5} />
          <Path d="M36 23 Q38 32 44 33" fill="none" stroke={detail} strokeWidth={1.3} />
          <Path d="M64 23 Q62 32 56 33" fill="none" stroke={detail} strokeWidth={1.3} />
        </>
      );
    case 'robe':
      return (
        <>
          <Path
            {...common}
            d="M40 14 L45 14 Q50 22 55 14 L60 14 L63 34 L57 41 L77 86 L23 86 L43 41 L37 34 Z"
          />
          <Line x1="43" y1="41" x2="57" y2="41" stroke={detail} strokeWidth={1.5} />
          <Circle cx="38" cy="66" r="2.2" fill="#FFFFFF" opacity={0.7} />
          <Circle cx="55" cy="56" r="2.2" fill="#FFFFFF" opacity={0.7} />
          <Circle cx="62" cy="74" r="2.2" fill="#FFFFFF" opacity={0.7} />
          <Circle cx="47" cy="78" r="2.2" fill="#FFFFFF" opacity={0.7} />
        </>
      );
    case 'jupe':
      return (
        <>
          <Path {...common} d="M36 26 L64 26 L77 78 L23 78 Z" />
          <Line x1="36" y1="32" x2="64" y2="32" stroke={detail} strokeWidth={1.5} />
          <Line x1="44" y1="32" x2="38" y2="78" stroke={detail} strokeWidth={1.2} />
          <Line x1="50" y1="32" x2="50" y2="78" stroke={detail} strokeWidth={1.2} />
          <Line x1="56" y1="32" x2="62" y2="78" stroke={detail} strokeWidth={1.2} />
        </>
      );
    case 'baskets':
      return (
        <>
          <Path
            {...common}
            d="M15 64 Q16 48 28 46 L42 43 Q50 53 64 55 L79 58 Q86 60 86 68 L86 70 L15 70 Z"
          />
          <Rect x="14" y="69" width="73" height="8" rx="4" fill="#FFFFFF" stroke="rgba(30,21,51,0.22)" strokeWidth={1.5} />
          <Line x1="36" y1="49" x2="44" y2="56" stroke={detail} strokeWidth={1.5} />
          <Line x1="42" y1="47" x2="50" y2="56" stroke={detail} strokeWidth={1.5} />
          <Path d="M54 62 Q64 58 74 62" fill="none" stroke="#3F8F5A" strokeWidth={2.5} strokeLinecap="round" />
        </>
      );
    case 'sac':
      return (
        <>
          <Path
            d="M37 42 Q37 22 50 22 Q63 22 63 42"
            fill="none"
            stroke={common.fill}
            strokeWidth={5}
            strokeLinecap="round"
          />
          <Path
            d="M37 42 Q37 22 50 22 Q63 22 63 42"
            fill="none"
            stroke="rgba(30,21,51,0.15)"
            strokeWidth={1}
          />
          <Rect x="24" y="40" width="52" height="42" rx="8" {...common} />
          <Line x1="24" y1="54" x2="76" y2="54" stroke={detail} strokeWidth={1.5} />
          <Rect x="46" y="51" width="8" height="7" rx="2" fill="#D4AF37" />
        </>
      );
  }
}

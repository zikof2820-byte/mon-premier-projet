import { Ionicons } from '@expo/vector-icons';
import { CameraView, useCameraPermissions } from 'expo-camera';
import * as ImagePicker from 'expo-image-picker';
import { router } from 'expo-router';
import { useRef, useState } from 'react';
import { ActivityIndicator, Image, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { analyzePhotos } from '@/data/ai';
import { backdropForType, hueForColor } from '@/data/catalog';
import { useStore } from '@/data/store';
import { colors, radius } from '@/theme';

/** Photos à prendre, dans l'ordre. */
const SHOTS = [
  { key: 'face', label: 'Face', hint: "Photo de face : centre l'article dans le cadre" },
  { key: 'dos', label: 'Dos', hint: "Retourne l'article et prends le dos" },
  { key: 'etiquette', label: 'Étiquette', hint: "Prends l'étiquette de près (marque, taille)" },
  { key: 'details', label: 'Détails', hint: 'Montre les détails et les défauts éventuels' },
] as const;

/** Conseils du coach photo (fixes, sans IA). */
const TIPS: { icon: keyof typeof Ionicons.glyphMap; text: string }[] = [
  { icon: 'sunny-outline', text: 'Mets-toi près d’une fenêtre' },
  { icon: 'resize-outline', text: 'Pose l’article bien à plat' },
  { icon: 'pricetag-outline', text: 'Prends aussi l’étiquette et les défauts' },
];

export default function PhotoCoachScreen() {
  const insets = useSafeAreaInsets();
  const { addItem, setPhotoDraft } = useStore();
  const [permission, requestPermission] = useCameraPermissions();
  const cameraRef = useRef<CameraView>(null);
  const [ready, setReady] = useState(false);
  const [cameraError, setCameraError] = useState(false);
  const [photos, setPhotos] = useState<(string | null)[]>(SHOTS.map(() => null));
  const [current, setCurrent] = useState(0);
  const [analyzing, setAnalyzing] = useState(false);

  const taken = photos.filter((p): p is string => !!p);
  const nextEmpty = (list: (string | null)[], from: number) => {
    for (let k = 1; k <= list.length; k++) {
      const i = (from + k) % list.length;
      if (!list[i]) return i;
    }
    return from;
  };

  const storePhoto = (uri: string) => {
    const next = [...photos];
    next[current] = uri;
    setPhotos(next);
    setCurrent(nextEmpty(next, current));
  };

  const shoot = async () => {
    if (!cameraRef.current || !ready) return;
    try {
      const pic = await cameraRef.current.takePictureAsync({ quality: 0.7 });
      if (pic?.uri) storePhoto(pic.uri);
    } catch {
      setCameraError(true);
    }
  };

  const importPhotos = async () => {
    const res = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ['images'],
      allowsMultipleSelection: true,
      selectionLimit: SHOTS.length,
      quality: 0.7,
    });
    if (res.canceled) return;
    const next = [...photos];
    let slot = current;
    for (const asset of res.assets) {
      // remplit la photo en cours, puis les emplacements vides suivants
      if (next[slot]) slot = next.findIndex((p) => !p);
      if (slot < 0) break;
      next[slot] = asset.uri;
    }
    setPhotos(next);
    setCurrent(nextEmpty(next, Math.max(slot, 0)));
  };

  const analyze = async (uris: string[]) => {
    setAnalyzing(true);
    const result = await analyzePhotos(uris);
    const itemId = `p${Date.now()}`;
    // L'article est ajouté automatiquement au Stock (en brouillon, au prix conseillé).
    addItem({
      id: itemId,
      name: result.fields.name,
      brand: result.fields.brand,
      size: result.fields.size || '—',
      color: result.fields.color,
      condition: result.fields.condition,
      garment: result.garment,
      hue: hueForColor(result.fields.color),
      backdrop: backdropForType(result.garment),
      purchasePrice: 0,
      purchaseUnknown: true,
      price: result.estimate.recommended,
      status: 'brouillon',
      addedAt: new Date(),
      photoUri: uris[0],
    });
    setPhotoDraft({ id: itemId, photos: uris, result, itemId });
    setAnalyzing(false);
    router.back();
  };

  const shot = SHOTS[current];
  const cameraUsable = permission?.granted && !cameraError;

  return (
    <View style={[styles.screen, { paddingTop: insets.top + 8, paddingBottom: insets.bottom + 12 }]}>
      <View style={styles.topBar}>
        <Pressable onPress={() => router.back()} hitSlop={10} accessibilityLabel="Fermer" style={styles.roundBtn}>
          <Ionicons name="close" size={22} color="#FFFFFF" />
        </Pressable>
        <Text style={styles.topTitle}>Coach photo</Text>
        <View style={{ width: 40 }} />
      </View>

      {/* Liste des photos à prendre */}
      <View style={styles.checklist}>
        {SHOTS.map((s, i) => {
          const uri = photos[i];
          const active = i === current;
          return (
            <Pressable
              key={s.key}
              onPress={() => setCurrent(i)}
              accessibilityRole="button"
              accessibilityLabel={`Photo ${s.label}${uri ? ' (prise)' : ''}`}
              style={[styles.slot, active && styles.slotActive]}
            >
              {uri ? (
                <Image source={{ uri }} style={styles.slotImg} />
              ) : (
                <View style={styles.slotEmpty}>
                  <Ionicons name="camera-outline" size={18} color="#B9A7EE" />
                </View>
              )}
              <View style={styles.slotLabelRow}>
                {uri && <Ionicons name="checkmark-circle" size={12} color="#86EFAC" />}
                <Text style={[styles.slotLabel, active && { color: '#FFFFFF' }]}>{s.label}</Text>
              </View>
            </Pressable>
          );
        })}
      </View>

      {/* Viseur avec cadre de centrage */}
      <View style={styles.viewfinder}>
        {cameraUsable ? (
          <CameraView
            ref={cameraRef}
            style={StyleSheet.absoluteFill}
            facing="back"
            onCameraReady={() => setReady(true)}
            onMountError={() => setCameraError(true)}
          />
        ) : (
          <View style={styles.noCamera}>
            <Ionicons name="camera-outline" size={36} color="#B9A7EE" />
            {!permission ? (
              <Text style={styles.noCameraText}>Ouverture de l’appareil photo…</Text>
            ) : permission.granted || cameraError || !permission.canAskAgain ? (
              <Text style={styles.noCameraText}>
                Appareil photo indisponible ou non autorisé. Tu peux importer tes photos depuis ta galerie.
              </Text>
            ) : (
              <>
                <Text style={styles.noCameraText}>Autorise l’appareil photo pour photographier ton article.</Text>
                <Pressable onPress={requestPermission} style={styles.allowBtn} accessibilityRole="button">
                  <Text style={styles.allowText}>Autoriser l’appareil photo</Text>
                </Pressable>
              </>
            )}
          </View>
        )}
        <View style={styles.frameWrap} pointerEvents="none">
          <View style={styles.frame}>
            <View style={[styles.corner, styles.tl]} />
            <View style={[styles.corner, styles.tr]} />
            <View style={[styles.corner, styles.bl]} />
            <View style={[styles.corner, styles.br]} />
          </View>
          {cameraUsable && (
            <View style={styles.hintPill}>
              <Text style={styles.hintText}>{shot.hint}</Text>
            </View>
          )}
        </View>
      </View>

      {/* Conseils */}
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        style={{ flexGrow: 0 }}
        contentContainerStyle={styles.tips}
      >
        {TIPS.map((t) => (
          <View key={t.text} style={styles.tip}>
            <Ionicons name={t.icon} size={15} color="#E4D8FD" />
            <Text style={styles.tipText}>{t.text}</Text>
          </View>
        ))}
      </ScrollView>

      {/* Commandes */}
      <View style={styles.controls}>
        <Pressable onPress={importPhotos} style={styles.sideBtn} accessibilityRole="button" accessibilityLabel="Importer">
          <Ionicons name="images-outline" size={24} color="#FFFFFF" />
          <Text style={styles.sideText}>Importer</Text>
        </Pressable>
        <Pressable
          onPress={shoot}
          disabled={!cameraUsable || !ready}
          accessibilityRole="button"
          accessibilityLabel={`Prendre la photo ${shot.label}`}
          style={[styles.shutter, (!cameraUsable || !ready) && { opacity: 0.35 }]}
        >
          <View style={styles.shutterInner} />
        </Pressable>
        <Pressable
          onPress={() => analyze(taken)}
          disabled={taken.length === 0}
          style={[styles.sideBtn, taken.length === 0 && { opacity: 0.35 }]}
          accessibilityRole="button"
          accessibilityLabel="Analyser les photos"
        >
          <Ionicons name="sparkles" size={24} color="#FFFFFF" />
          <Text style={styles.sideText}>Analyser{taken.length ? ` (${taken.length})` : ''}</Text>
        </Pressable>
      </View>

      <Pressable onPress={() => analyze([])} accessibilityRole="button" style={{ alignSelf: 'center', padding: 6 }}>
        <Text style={styles.demoLink}>Mode démo : tester avec un article d’exemple</Text>
      </Pressable>

      {analyzing && (
        <View style={styles.overlay}>
          <ActivityIndicator size="large" color="#FFFFFF" />
          <Text style={styles.overlayTitle}>Analyse des photos…</Text>
          <Text style={styles.overlayText}>Type, marque, couleur, taille, état et défauts visibles</Text>
        </View>
      )}
    </View>
  );
}

const CORNER = 34;

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: '#140D24', gap: 12 },
  topBar: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 16 },
  roundBtn: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: 'rgba(255,255,255,0.12)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  topTitle: { color: '#FFFFFF', fontSize: 18, fontWeight: '800' },
  checklist: { flexDirection: 'row', gap: 8, paddingHorizontal: 16 },
  slot: {
    flex: 1,
    borderRadius: 14,
    padding: 4,
    gap: 4,
    borderWidth: 2,
    borderColor: 'transparent',
    backgroundColor: 'rgba(255,255,255,0.06)',
    alignItems: 'center',
  },
  slotActive: { borderColor: colors.primary, backgroundColor: 'rgba(124,58,237,0.25)' },
  slotImg: { width: '100%', aspectRatio: 1, borderRadius: 10 },
  slotEmpty: {
    width: '100%',
    aspectRatio: 1,
    borderRadius: 10,
    borderWidth: 1,
    borderStyle: 'dashed',
    borderColor: 'rgba(185,167,238,0.5)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  slotLabelRow: { flexDirection: 'row', alignItems: 'center', gap: 3 },
  slotLabel: { color: '#B9A7EE', fontSize: 12, fontWeight: '700' },
  viewfinder: {
    flex: 1,
    marginHorizontal: 16,
    borderRadius: radius.lg,
    overflow: 'hidden',
    backgroundColor: '#22183A',
  },
  noCamera: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 32, gap: 12 },
  noCameraText: { color: '#D8CCF8', fontSize: 15, textAlign: 'center', lineHeight: 21 },
  allowBtn: { backgroundColor: colors.primary, borderRadius: radius.md, paddingHorizontal: 18, paddingVertical: 12 },
  allowText: { color: '#FFFFFF', fontWeight: '700', fontSize: 15 },
  frameWrap: { ...StyleSheet.absoluteFill, alignItems: 'center', justifyContent: 'center', padding: 28 },
  frame: { width: '100%', flex: 1, maxWidth: 360 },
  corner: { position: 'absolute', width: CORNER, height: CORNER, borderColor: '#FFFFFF' },
  tl: { top: 0, left: 0, borderTopWidth: 4, borderLeftWidth: 4, borderTopLeftRadius: 18 },
  tr: { top: 0, right: 0, borderTopWidth: 4, borderRightWidth: 4, borderTopRightRadius: 18 },
  bl: { bottom: 0, left: 0, borderBottomWidth: 4, borderLeftWidth: 4, borderBottomLeftRadius: 18 },
  br: { bottom: 0, right: 0, borderBottomWidth: 4, borderRightWidth: 4, borderBottomRightRadius: 18 },
  hintPill: {
    position: 'absolute',
    bottom: 40,
    backgroundColor: 'rgba(20,13,36,0.75)',
    borderRadius: radius.pill,
    paddingHorizontal: 14,
    paddingVertical: 8,
    maxWidth: '90%',
  },
  hintText: { color: '#FFFFFF', fontSize: 13, fontWeight: '600', textAlign: 'center' },
  tips: { gap: 8, paddingHorizontal: 16, alignItems: 'center' },
  tip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    backgroundColor: 'rgba(255,255,255,0.08)',
    borderRadius: radius.pill,
    paddingHorizontal: 12,
    paddingVertical: 8,
  },
  tipText: { color: '#E4D8FD', fontSize: 13, fontWeight: '600' },
  controls: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-around', paddingHorizontal: 16 },
  sideBtn: { alignItems: 'center', gap: 4, width: 96 },
  sideText: { color: '#FFFFFF', fontSize: 12, fontWeight: '700' },
  shutter: {
    width: 76,
    height: 76,
    borderRadius: 38,
    borderWidth: 4,
    borderColor: '#FFFFFF',
    alignItems: 'center',
    justifyContent: 'center',
  },
  shutterInner: { width: 58, height: 58, borderRadius: 29, backgroundColor: colors.primary },
  demoLink: { color: '#B9A7EE', fontSize: 13, textDecorationLine: 'underline' },
  overlay: {
    ...StyleSheet.absoluteFill,
    backgroundColor: 'rgba(20,13,36,0.92)',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 10,
    padding: 32,
  },
  overlayTitle: { color: '#FFFFFF', fontSize: 20, fontWeight: '800' },
  overlayText: { color: '#D8CCF8', fontSize: 14, textAlign: 'center' },
});

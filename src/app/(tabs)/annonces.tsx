import { Ionicons } from '@expo/vector-icons';
import * as Clipboard from 'expo-clipboard';
import { router } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { Image, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { Card, Chip, Field, PrimaryButton, Screen } from '@/components/ui';
import { buildListing, estimatePrice, listingToText, type Listing, type PriceEstimate } from '@/data/ai';
import { CONDITIONS } from '@/data/labels';
import { useStore } from '@/data/store';
import { colors, euro, radius } from '@/theme';

export default function AnnoncesScreen() {
  const { photoDraft } = useStore();
  const [name, setName] = useState('');
  const [brand, setBrand] = useState('');
  const [size, setSize] = useState('');
  const [color, setColor] = useState('');
  const [condition, setCondition] = useState(CONDITIONS[2]);
  const [listing, setListing] = useState<Listing | null>(null);
  const [estimate, setEstimate] = useState<PriceEstimate | null>(null);
  const [copied, setCopied] = useState(false);
  // Infos de la dernière « annonce en photo » (null si l'annonce a été faite à la main)
  const [fromPhoto, setFromPhoto] = useState<{ photos: string[]; sizeVisible: boolean } | null>(null);
  const handledDraft = useRef<string | null>(null);

  // Quand l'IA a analysé des photos : remplit les champs et affiche l'annonce générée.
  useEffect(() => {
    if (!photoDraft || handledDraft.current === photoDraft.id) return;
    handledDraft.current = photoDraft.id;
    const { result, photos } = photoDraft;
    setName(result.fields.name);
    setBrand(result.fields.brand);
    setSize(result.fields.size);
    setColor(result.fields.color);
    setCondition(result.fields.condition);
    setListing(result.listing);
    setEstimate(result.estimate);
    setFromPhoto({ photos, sizeVisible: result.sizeVisible });
    setCopied(false);
  }, [photoDraft]);

  const canGenerate = name.trim().length > 0;

  const generate = () => {
    const fields = { name, brand, size, color, condition };
    setListing(buildListing(fields));
    setEstimate(estimatePrice(fields));
    setFromPhoto(null);
    setCopied(false);
  };

  const copy = async () => {
    if (!listing) return;
    await Clipboard.setStringAsync(listingToText(listing));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <Screen title="Créer une annonce">
      <Card style={styles.photoCard}>
        <View style={styles.photoHead}>
          <View style={styles.photoIcon}>
            <Ionicons name="camera" size={22} color="#FFFFFF" />
          </View>
          <View style={{ flex: 1 }}>
            <Text style={styles.photoTitle}>Annonce en photo</Text>
            <Text style={styles.photoText}>
              L’IA détecte le type, la marque, la couleur, la taille et l’état, puis écrit l’annonce.
            </Text>
          </View>
        </View>
        <PrimaryButton label="Prendre une photo / Importer" icon="camera-outline" onPress={() => router.push('/photo')} />
      </Card>

      <Text style={styles.or}>ou remplis à la main</Text>

      <Card style={{ gap: 14 }}>
        <Field label="Nom de l'article *" value={name} onChange={setName} placeholder="Ex. Pull col roulé" />
        <Field label="Marque" value={brand} onChange={setBrand} placeholder="Ex. Zara" />
        <View style={{ flexDirection: 'row', gap: 12 }}>
          <View style={{ flex: 1 }}>
            <Field label="Taille" value={size} onChange={setSize} placeholder="Ex. M" />
          </View>
          <View style={{ flex: 1 }}>
            <Field label="Couleur" value={color} onChange={setColor} placeholder="Ex. Beige" />
          </View>
        </View>
        {fromPhoto && !fromPhoto.sizeVisible && !size && (
          <Text style={styles.warn}>Taille non visible sur les photos : vérifie l’étiquette et complète le champ.</Text>
        )}
        <Text style={styles.label}>État</Text>
        <View style={styles.wrap}>
          {CONDITIONS.map((c) => (
            <Chip key={c} label={c} active={condition === c} onPress={() => setCondition(c)} />
          ))}
        </View>
      </Card>

      <PrimaryButton label="Générer l'annonce" icon="sparkles" onPress={generate} disabled={!canGenerate} />

      {fromPhoto && (
        <View style={styles.added}>
          <Ionicons name="checkmark-circle" size={20} color={colors.success} />
          <Text style={styles.addedText}>Article ajouté au Stock (brouillon, au prix conseillé)</Text>
        </View>
      )}

      {listing && (
        <Card style={{ gap: 12 }}>
          {fromPhoto && fromPhoto.photos.length > 0 && (
            <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>
              {fromPhoto.photos.map((uri) => (
                <Image key={uri} source={{ uri }} style={styles.thumb} />
              ))}
            </ScrollView>
          )}
          <Text style={styles.sectionLabel}>Titre</Text>
          <Text selectable style={styles.title}>
            {listing.title}
          </Text>
          <Text style={styles.sectionLabel}>Description</Text>
          <Text selectable style={styles.description}>
            {listing.description}
          </Text>
          <Text style={styles.sectionLabel}>Mots-clés</Text>
          <View style={styles.wrap}>
            {listing.keywords.map((k) => (
              <View key={k} style={styles.keyword}>
                <Text style={styles.keywordText}>{k}</Text>
              </View>
            ))}
          </View>
          <Pressable
            accessibilityRole="button"
            onPress={copy}
            style={({ pressed }) => [styles.copyBtn, copied && styles.copyBtnDone, pressed && { opacity: 0.8 }]}
          >
            <Ionicons name={copied ? 'checkmark' : 'copy-outline'} size={18} color={copied ? colors.success : colors.primary} />
            <Text style={[styles.copyText, copied && { color: colors.success }]}>{copied ? 'Copié !' : 'Copier'}</Text>
          </Pressable>
          <Text style={styles.help}>Colle ensuite le texte dans ton annonce.</Text>
        </Card>
      )}

      {estimate && (
        <Card style={{ gap: 12 }}>
          <Text style={styles.sectionLabel}>Estimation du prix</Text>
          <View style={{ alignItems: 'center', gap: 2 }}>
            <Text style={styles.priceLabel}>Prix conseillé</Text>
            <Text style={styles.priceValue}>{euro(estimate.recommended)}</Text>
          </View>
          <View style={{ flexDirection: 'row', gap: 10 }}>
            <View style={[styles.range, { backgroundColor: colors.warningSoft }]}>
              <Ionicons name="flash-outline" size={16} color={colors.warning} />
              <Text style={[styles.rangeLabel, { color: colors.warning }]}>Vente rapide</Text>
              <Text style={styles.rangeValue}>{euro(estimate.quick)}</Text>
            </View>
            <View style={[styles.range, { backgroundColor: colors.successSoft }]}>
              <Ionicons name="trending-up-outline" size={16} color={colors.success} />
              <Text style={[styles.rangeLabel, { color: colors.success }]}>Prix max</Text>
              <Text style={styles.rangeValue}>{euro(estimate.max)}</Text>
            </View>
          </View>
          <Text style={styles.explanation}>{estimate.explanation}</Text>
        </Card>
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  photoCard: { gap: 14, borderWidth: 2, borderColor: colors.primarySoft },
  photoHead: { flexDirection: 'row', gap: 12, alignItems: 'center' },
  photoIcon: {
    width: 44,
    height: 44,
    borderRadius: 14,
    backgroundColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
  },
  photoTitle: { fontSize: 17, fontWeight: '800', color: colors.text },
  photoText: { fontSize: 13, color: colors.textMuted, lineHeight: 18, marginTop: 2 },
  or: { textAlign: 'center', color: colors.textMuted, fontSize: 13, fontWeight: '600' },
  label: { fontSize: 14, fontWeight: '600', color: colors.text },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  warn: { fontSize: 13, color: colors.warning, fontWeight: '600' },
  added: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: colors.successSoft,
    borderRadius: radius.md,
    padding: 12,
  },
  addedText: { flex: 1, color: colors.success, fontWeight: '700', fontSize: 14 },
  thumb: { width: 72, height: 72, borderRadius: 12 },
  sectionLabel: { fontSize: 12, fontWeight: '700', color: colors.primary, textTransform: 'uppercase', letterSpacing: 0.6 },
  title: { fontSize: 17, fontWeight: '700', color: colors.text, lineHeight: 23 },
  description: { fontSize: 15, color: colors.text, lineHeight: 22 },
  keyword: { backgroundColor: colors.primaryTint, borderRadius: radius.pill, paddingHorizontal: 10, paddingVertical: 5 },
  keywordText: { color: colors.primaryDark, fontSize: 13, fontWeight: '600' },
  copyBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    borderRadius: radius.md,
    paddingVertical: 13,
    backgroundColor: colors.primarySoft,
  },
  copyBtnDone: { backgroundColor: colors.successSoft },
  copyText: { fontSize: 16, fontWeight: '700', color: colors.primary },
  help: { fontSize: 13, color: colors.textMuted, textAlign: 'center' },
  priceLabel: { fontSize: 13, color: colors.textMuted, fontWeight: '600' },
  priceValue: { fontSize: 36, fontWeight: '800', color: colors.primary, letterSpacing: -1 },
  range: { flex: 1, borderRadius: radius.md, padding: 12, alignItems: 'center', gap: 2 },
  rangeLabel: { fontSize: 12, fontWeight: '700' },
  rangeValue: { fontSize: 20, fontWeight: '800', color: colors.text },
  explanation: { fontSize: 14, color: colors.textMuted, lineHeight: 20 },
});

import { Ionicons } from '@expo/vector-icons';
import * as Clipboard from 'expo-clipboard';
import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { Card, Chip, Field, PrimaryButton, Screen } from '@/components/ui';
import { CONDITIONS } from '@/data/labels';
import { colors, radius } from '@/theme';

type Listing = { title: string; description: string };

/** Génère un exemple d'annonce à partir des infos saisies (modèle local, sans connexion). */
function generateListing(f: { name: string; brand: string; size: string; color: string; condition: string }): Listing {
  const name = f.name.trim();
  const brand = f.brand.trim();
  const size = f.size.trim();
  const color = f.color.trim();

  const title = [name, brand, color.toLowerCase(), size && `taille ${size}`].filter(Boolean).join(' – ');

  const lines = [
    `${name}${brand ? ` de la marque ${brand}` : ''}, en ${f.condition.toLowerCase()}.`,
    '',
    `✨ État : ${f.condition}`,
    size ? `📏 Taille : ${size}` : null,
    color ? `🎨 Couleur : ${color}` : null,
    brand ? `🏷️ Marque : ${brand}` : null,
    '',
    'Pièce lavée et prête à porter, envoyée soigneusement pliée sous 24–48 h.',
    "N'hésite pas si tu as une question ou pour un lot, je fais un petit prix 😊",
    '',
    ['#' + name.split(' ')[0]?.toLowerCase(), brand && '#' + brand.toLowerCase().replace(/[^a-z0-9]/g, ''), '#secondemain', '#mode']
      .filter(Boolean)
      .join(' '),
  ].filter((l): l is string => l !== null);

  return { title, description: lines.join('\n') };
}

export default function AnnoncesScreen() {
  const [name, setName] = useState('');
  const [brand, setBrand] = useState('');
  const [size, setSize] = useState('');
  const [color, setColor] = useState('');
  const [condition, setCondition] = useState(CONDITIONS[2]);
  const [listing, setListing] = useState<Listing | null>(null);
  const [copied, setCopied] = useState(false);

  const canGenerate = name.trim().length > 0;

  const generate = () => {
    setListing(generateListing({ name, brand, size, color, condition }));
    setCopied(false);
  };

  const copy = async () => {
    if (!listing) return;
    await Clipboard.setStringAsync(`${listing.title}\n\n${listing.description}`);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <Screen title="Créer une annonce">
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
        <Text style={styles.label}>État</Text>
        <View style={styles.wrap}>
          {CONDITIONS.map((c) => (
            <Chip key={c} label={c} active={condition === c} onPress={() => setCondition(c)} />
          ))}
        </View>
      </Card>

      <PrimaryButton label="Générer l'annonce" icon="sparkles" onPress={generate} disabled={!canGenerate} />

      {listing && (
        <Card style={{ gap: 12 }}>
          <Text style={styles.sectionLabel}>Titre</Text>
          <Text selectable style={styles.title}>
            {listing.title}
          </Text>
          <Text style={styles.sectionLabel}>Description</Text>
          <Text selectable style={styles.description}>
            {listing.description}
          </Text>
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
    </Screen>
  );
}

const styles = StyleSheet.create({
  label: { fontSize: 14, fontWeight: '600', color: colors.text },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  sectionLabel: { fontSize: 12, fontWeight: '700', color: colors.primary, textTransform: 'uppercase', letterSpacing: 0.6 },
  title: { fontSize: 17, fontWeight: '700', color: colors.text, lineHeight: 23 },
  description: { fontSize: 15, color: colors.text, lineHeight: 22 },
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
});

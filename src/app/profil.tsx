import { ScrollView, StyleSheet, Text } from 'react-native';
import { EmptyState } from '@/components/ui';
import { colors } from '@/theme';

export default function ProfilScreen() {
  return (
    <ScrollView style={{ backgroundColor: colors.bg }} contentContainerStyle={styles.content}>
      <EmptyState
        icon="person-circle-outline"
        title="Bientôt disponible"
        text="Ton profil, ton abonnement et ta compta arriveront ici."
      />
      <Text style={styles.note}>Mode démo · aucune connexion à une plateforme</Text>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: { padding: 20 },
  note: { textAlign: 'center', color: colors.textMuted, fontSize: 13 },
});

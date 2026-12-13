import { EmptyState, Screen } from '@/components/ui';

export default function ScannerScreen() {
  return (
    <Screen title="Scanner">
      <EmptyState
        icon="scan"
        title="Bientôt disponible"
        text="Tu pourras bientôt scanner tes photos et captures d'écran ici."
      />
    </Screen>
  );
}

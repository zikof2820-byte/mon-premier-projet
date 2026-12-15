import { defineConfig } from 'vite';

// base './' : le jeu fonctionne depuis n'importe quel dossier
// (GitHub Pages, et plus tard Capacitor sur iPhone / Android).
export default defineConfig({
  base: './',
  build: {
    outDir: 'dist',
    target: 'es2020',
    chunkSizeWarningLimit: 1200,
  },
  server: { host: true },
});

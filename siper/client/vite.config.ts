/**
 * Vite ayarları.
 * - base "./": oyun herhangi bir alt klasörden de açılabilsin (statik site / oyun sunucusu).
 * - Geliştirmede telefondan aynı Wi-Fi üzerinden test için --host açık.
 */
import { defineConfig } from "vite";

export default defineConfig({
  base: "./",
  server: { host: true, port: 5173 },
  preview: { host: true, port: 4173 },
  build: {
    target: "es2022",
    outDir: "dist",
    // Dokular ayrı dosya kalsın (önbelleğe alınabilsin).
    assetsInlineLimit: 0,
    chunkSizeWarningLimit: 1500,
    sourcemap: false,
  },
});

/**
 * Vite ayarları.
 * - base "./": oyun herhangi bir alt klasörden de açılabilsin (statik site / oyun sunucusu).
 * - Geliştirmede telefondan aynı Wi-Fi üzerinden test için --host açık.
 */
import { defineConfig } from "vite";

// Sürüm etiketi: Render (RENDER_GIT_COMMIT) veya GitHub Actions (GITHUB_SHA) commit kodu; yerelde tarih/saat kullanılır.
const BUILD = (process.env.RENDER_GIT_COMMIT || process.env.GITHUB_SHA || "").slice(0, 7) || new Date().toISOString().slice(5, 16).replace("T", " ");

export default defineConfig({
  base: "./",
  define: { __BUILD__: JSON.stringify(BUILD) },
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

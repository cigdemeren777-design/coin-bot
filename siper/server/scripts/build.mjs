/**
 * Sunucuyu tek bir JavaScript dosyasına paketler (dist/index.js).
 * Ortak kod (@siper/shared) pakete gömülür; npm paketleri dışarıda kalır.
 */
import { build } from "esbuild";
import { readFileSync } from "node:fs";

const pkg = JSON.parse(readFileSync(new URL("../package.json", import.meta.url), "utf8"));
const external = Object.keys(pkg.dependencies).filter((d) => !d.startsWith("@siper/"));

await build({
  entryPoints: ["src/index.ts"],
  bundle: true,
  platform: "node",
  format: "esm",
  target: "node22",
  outfile: "dist/index.js",
  sourcemap: true,
  external: [...external, "@colyseus/*"],
  banner: {
    // ESM pakette require() kullanan bağımlılıklar için
    js: "import { createRequire as __cr } from 'node:module'; const require = __cr(import.meta.url);",
  },
  logLevel: "info",
});

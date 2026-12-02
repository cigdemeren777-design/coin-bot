// oyun/index.html dosyasını Android uygulaması için tam bir HTML belgesine sarar.
import { readFileSync, writeFileSync, mkdirSync, copyFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, '..', '..', 'oyun', 'index.html'), 'utf8');
const head = '<!doctype html><html lang="tr"><head><meta charset="utf-8">' +
  '<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">' +
  '<meta name="theme-color" content="#0a1430">' +
  '<style>html,body{margin:0;height:100%;background:#0a1430;-webkit-tap-highlight-color:transparent;-webkit-user-select:none;user-select:none}</style>' +
  '<script src="capacitor.js"></script>' +
  '</head><body>';
const out = join(here, '..', 'www');
mkdirSync(out, { recursive: true });
writeFileSync(join(out, 'index.html'), head + src + '</body></html>');
copyFileSync(join(here, '..', 'node_modules', '@capacitor', 'core', 'dist', 'capacitor.js'), join(out, 'capacitor.js'));
console.log('www/index.html hazır (' + src.length + ' bayt)');

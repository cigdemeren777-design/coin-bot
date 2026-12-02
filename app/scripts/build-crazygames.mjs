// CrazyGames sürümünü üretir: crazygames/coin-yakala-crazygames.zip
// - Oyunun Türkçe kaynağından İngilizce sürüm çıkarır; tarayıcı dili Türkçe ise Türkçe açılır.
// - Yazı tiplerini dosyanın içine gömer (dışarıya istek yok).
// - CrazyGames SDK v3'ü yükler (reklam, kayıt, oyun anı bildirimleri).
import { readFileSync, writeFileSync, mkdirSync, rmSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { EN } from './i18n-en.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '..', '..');
const fontDir = join(here, '..', 'node_modules', '@fontsource');
const out = join(root, 'crazygames');

let tr = readFileSync(join(root, 'oyun', 'index.html'), 'utf8');
// Yayın sayfasına özgü baş kısmı (title, claude meta, Google Fonts) çıkar
tr = tr.replace(/^[\s\S]*?(?=<style>)/, '');

// --- İngilizce sürüm ---
let en = tr, bad = 0;
for (const [from, to, want = 1] of EN) {
  const n = en.split(from).length - 1;
  if (n !== want) { console.error(`Çeviri eşleşmedi (${n}/${want}): ${from.slice(0, 80)}`); bad++; continue; }
  en = en.split(from).join(to);
}
if (bad) process.exit(1);
// Kalan Türkçe metin var mı? (yorum satırları hariç)
const left = en.split('\n').map((l, i) => [i + 1, l]).filter(([, l]) => /[çğıöşüÇĞİÖŞÜ]/.test(l.replace(/\/\*.*?\*\/|\/\/.*$/g, '')) && !/^\s*(\/\*|\/\/|[A-Z]+ )/.test(l));
if (left.length) { console.error('Çevrilmemiş satırlar:'); for (const [i, l] of left) console.error(i + ': ' + l.trim().slice(0, 140)); process.exit(1); }

// --- yazı tipleri (latin + latin-ext, Türkçe harfler için) ---
const fontCss = [['lilita-one', '400'], ['nunito', '600'], ['nunito', '800']].map(([fam, w]) =>
  readFileSync(join(fontDir, fam, `${w}.css`), 'utf8')
    .split('@font-face').filter(b => /files\/[a-z-]+?-latin(-ext)?-\d+-normal\.woff2/.test(b))
    .map(b => '@font-face' + b.replace(/src:[^;]+;/, m => {
      const f = m.match(/files\/([^)]+\.woff2)/)[1];
      return `src:url(data:font/woff2;base64,${readFileSync(join(fontDir, fam, 'files', f)).toString('base64')}) format('woff2');`;
    })).join('')
).join('').replace(/\/\*[^*]*\*\//g, '').replace(/\s+/g, ' ');

const js = s => JSON.stringify(s).replace(/</g, '\\u003c');
const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">
<meta name="theme-color" content="#0a1430">
<title>Coin Yakala</title>
<style>${fontCss}</style>
<script src="https://sdk.crazygames.com/crazygames-sdk-v3.js"></script>
</head>
<body>
<script>
(function () {
  var tr = /^tr\\b/i.test((navigator.languages && navigator.languages[0]) || navigator.language || '');
  document.documentElement.lang = tr ? 'tr' : 'en';
  document.write(tr ? ${js(tr)} : ${js(en)});
})();
</script>
</body>
</html>
`;

rmSync(join(out, 'oyun'), { recursive: true, force: true });
rmSync(join(out, 'coin-yakala-crazygames.zip'), { force: true });
mkdirSync(join(out, 'oyun'), { recursive: true });
writeFileSync(join(out, 'oyun', 'index.html'), html);
execFileSync('zip', ['-q', '-j', join(out, 'coin-yakala-crazygames.zip'), join(out, 'oyun', 'index.html')]);
console.log(`crazygames/oyun/index.html ${(html.length / 1024).toFixed(0)} KB, zip hazır`);

// Oyunun yayın dosyalarını üretir. Kaynak: oyun/kaynak.html (Türkçe, düzenlenen dosya budur).
// - oyun/index.html: Claude sayfası ve Android uygulaması için
// - crazygames/oyun/index.html + crazygames/coin-yakala-crazygames.zip: CrazyGames için (SDK v3 ile)
// Her dosyada İngilizce ve Türkçe kopya birlikte durur; varsayılan İngilizce, oyuncunun seçtiği dil
// cihazda (localStorage) ve kayıtta (S.lang) saklanır. Yazı tipleri dosyanın içine gömülür.
import { readFileSync, writeFileSync, mkdirSync, rmSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { EN } from './i18n-en.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '..', '..');
const fontDir = join(here, '..', 'node_modules', '@fontsource');
const out = join(root, 'crazygames');

let tr = readFileSync(join(root, 'oyun', 'kaynak.html'), 'utf8');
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
const left = en.split('\n').map((l, i) => [i + 1, l]).filter(([, l]) => !l.includes('i18n:keep') && /[çğıöşüÇĞİÖŞÜ]/.test(l.replace(/\/\*.*?\*\/|\/\/.*$/g, '')) && !/^\s*(\/\*|\/\/|[A-Z]+ )/.test(l));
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
const loader = `<script>
(function () {
  var L = 'en', m = /lang=(en|tr)/.exec(location.hash);
  if (m) L = m[1]; else { try { var v = localStorage.getItem('coinYakalaLang'); if (v === 'en' || v === 'tr') L = v; } catch (e) {} }
  window.__LANG = L; document.documentElement.lang = L;
  var me = document.currentScript, r = document.createRange();
  r.selectNodeContents(me.parentNode);
  me.parentNode.insertBefore(r.createContextualFragment(L === 'tr' ? ${js(tr)} : ${js(en)}), me.nextSibling);
})();
</script>`;

// Claude sayfası / Android: gövdeye konan parça
writeFileSync(join(root, 'oyun', 'index.html'), `<title>Coin Yakala</title>
<meta name="claude:viewport-fit-sides" content="cover">
<!-- Bu dosya otomatik üretilir; oyunu oyun/kaynak.html içinde düzenle, sonra: cd app && npm run build:game -->
<style>${fontCss}</style>
${loader}
`);

// CrazyGames: tam belge + SDK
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
${loader}
</body>
</html>
`;

rmSync(join(out, 'oyun'), { recursive: true, force: true });
rmSync(join(out, 'coin-yakala-crazygames.zip'), { force: true });
mkdirSync(join(out, 'oyun'), { recursive: true });
writeFileSync(join(out, 'oyun', 'index.html'), html);
execFileSync('zip', ['-q', '-j', join(out, 'coin-yakala-crazygames.zip'), join(out, 'oyun', 'index.html')]);
console.log(`oyun/index.html ve crazygames/ hazır (${(html.length / 1024).toFixed(0)} KB)`);

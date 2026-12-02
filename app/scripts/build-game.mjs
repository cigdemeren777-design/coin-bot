// Oyunun yayın dosyalarını üretir. Kaynak: oyun/kaynak.html (Türkçe, düzenlenen dosya budur).
// - oyun/index.html: Claude sayfası ve Android uygulaması için
// - crazygames/oyun/index.html + crazygames/coin-yakala-crazygames.zip: CrazyGames için (SDK v3 ile)
// Her dosyada oyunun Türkçe kaynağı ve tüm dillerin çeviri tablosu durur; oyun açılırken seçili dile çevrilir.
// Varsayılan İngilizce; oyuncunun seçtiği dil cihazda (localStorage) ve kayıtta (S.lang) saklanır.
// Yazı tipleri dosyanın içine gömülür.
import { readFileSync, writeFileSync, mkdirSync, rmSync, readdirSync } from 'node:fs';
import vm from 'node:vm';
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

// --- çeviriler ---
// i18n-en.mjs: [Türkçe parça, İngilizce karşılığı, beklenen adet]. Diğer diller scripts/i18n/<kod>.txt
// dosyasında aynı sırayla "numara: karşılık" satırları olarak durur. Çeviri oyun açılırken uygulanır.
const FROM = EN.map(e => e[0]);
const langs = [{ code: 'en', flag: '🇬🇧', name: 'English', t: EN.map(e => e[1]) }];
for (const f of readdirSync(join(here, 'i18n')).filter(f => f.endsWith('.txt')).sort()) {
  const L = { t: [] };
  for (const line of readFileSync(join(here, 'i18n', f), 'utf8').split('\n')) {
    let m;
    if ((m = /^#(\w+) (.*)$/.exec(line))) L[m[1]] = m[2].trim();
    else if ((m = /^(\d+): (.*)$/.exec(line))) L.t[+m[1]] = m[2];
  }
  langs.push(L);
}
langs.push({ code: 'tr', flag: '🇹🇷', name: 'Türkçe', t: null });
// Bir değerin "kod iskeleti": değişkenler, HTML öznitelikleri, fonksiyon çağrıları, alan adları
const skel = v => {
  const vars = (v.match(/\$\{[^}]*\}/g) || []).filter(x => !x.includes('?'));
  const rest = v.replace(/\$\{[^}]*\}/g, '');
  const code = rest.match(/(?:id|data-[a-z]+|style|class)="[^"]*"|\b[a-zA-Z_][\w.]*\(|\b(?:name|perk|desc|price|lvl|excl|magnet|slow|double|shield): (?=['\d])|[`\[\]{}]/g) || [];
  return [...vars, ...code].sort().join(' ');
};
const apply = (src, t) => { for (let i = 0; i < FROM.length; i++) src = src.split(FROM[i]).join(t[i]); return src; };
let bad = 0;
const fail = msg => { console.error(msg); bad++; };
// İngilizce: her parça kaynakta beklenen sayıda geçmeli
{
  let s = tr;
  for (const [from, , want = 1] of EN) { const n = s.split(from).length - 1; if (n !== want) fail(`Eşleşmedi (${n}/${want}): ${from.slice(0, 80)}`); s = s.split(from).join('\u0000'); }
}
for (const L of langs.filter(l => l.t)) {
  for (let i = 0; i < FROM.length; i++) {
    const v = L.t[i];
    if (v == null) { fail(`${L.code}: ${i} numaralı satır eksik`); continue; }
    if (skel(v) !== skel(EN[i][1])) fail(`${L.code}: ${i} numaralı satırın kod yapısı İngilizceden farklı\n  en: ${EN[i][1]}\n  ${L.code}: ${v}`);
  }
  if (L.t.length !== FROM.length) fail(`${L.code}: ${L.t.length} satır var, ${FROM.length} olmalı`);
  if (bad) continue;
  const out = apply(tr, L.t);
  const turkish = L.code === 'en' ? /[çğıöşüÇĞİÖŞÜ]/ : /[ğışĞİŞ]/;
  out.split('\n').forEach((l, n) => { if (!l.includes('i18n:keep') && turkish.test(l.replace(/\/\*.*?\*\/|\/\/.*$/g, '')) && !/^\s*(\/\*|\/\/|[A-Z]+ )/.test(l)) fail(`${L.code}: çevrilmemiş satır ${n + 1}: ${l.trim().slice(0, 120)}`); });
  try { new vm.Script(out.slice(out.indexOf('<script>') + 8, out.lastIndexOf('</script>'))); } catch (e) { fail(`${L.code}: oyun kodu bozuldu: ${e.message}`); }
}
if (bad) process.exit(1);

// --- yazı tipleri (latin, latin-ext, kiril) ---
const fontCss = [['lilita-one', '400'], ['nunito', '600'], ['nunito', '800']].map(([fam, w]) =>
  readFileSync(join(fontDir, fam, `${w}.css`), 'utf8')
    .split('@font-face').filter(b => /files\/[a-z-]+?-(latin|latin-ext|cyrillic)-\d+-normal\.woff2/.test(b))
    .map(b => '@font-face' + b.replace(/src:[^;]+;/, m => {
      const f = m.match(/files\/([^)]+\.woff2)/)[1];
      return `src:url(data:font/woff2;base64,${readFileSync(join(fontDir, fam, 'files', f)).toString('base64')}) format('woff2');`;
    })).join('')
).join('').replace(/\/\*[^*]*\*\//g, '').replace(/\s+/g, ' ');

const js = s => JSON.stringify(s).replace(/</g, '\\u003c');
const codes = langs.map(l => l.code);
const loader = `<script>
(function () {
  var LANGS = ${js(langs.map(l => [l.code, l.flag, l.name]))}, OK = ${js(codes)};
  var L = 'en', m = /lang=([a-z]{2})/.exec(location.hash);
  if (m && OK.indexOf(m[1]) >= 0) L = m[1]; else { try { var v = localStorage.getItem('coinYakalaLang'); if (OK.indexOf(v) >= 0) L = v; } catch (e) {} }
  var html = ${js(tr)};
  if (L !== 'tr') {
    var F = ${js(FROM)}, T = ${js(Object.fromEntries(langs.filter(l => l.t).map(l => [l.code, l.t])))}[L];
    for (var i = 0; i < F.length; i++) html = html.split(F[i]).join(T[i]);
  }
  window.__LANG = L; window.__LANGS = LANGS; document.documentElement.lang = L;
  var me = document.currentScript, r = document.createRange();
  r.selectNodeContents(me.parentNode);
  me.parentNode.insertBefore(r.createContextualFragment(html), me.nextSibling);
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

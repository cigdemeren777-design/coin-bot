// FBX → GLB dönüştürücü (three.js FBXLoader + GLTFExporter, başsız tarayıcıda).
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage();
  p.on('console', (m) => console.log('[console]', m.text()));
  p.on('pageerror', (e) => console.log('[pageerror]', e.message));
  await p.goto('http://localhost:8765/index.html');
  await p.waitForFunction(() => window.ready);
  const r = await p.evaluate(() => window.convert());
  console.log(JSON.stringify(r.info, null, 1));
  fs.writeFileSync(process.argv[2], Buffer.from(r.b64, 'base64'));
  await b.close();
})();

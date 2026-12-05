// Exporte le faire-part en PNG (2400x3000) et JPG : node render.js
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1200, height: 1500 }, deviceScaleFactor: 2 });
  p.on('pageerror', e => console.error('pageerror:', e.message));
  await p.goto('file://' + path.join(__dirname, 'index.html'));
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(300);
  const el = await p.$('#poster');
  await el.screenshot({ path: path.join(__dirname, 'export', 'faire-part-nombre-bila.png') });
  await el.screenshot({ path: path.join(__dirname, 'export', 'faire-part-nombre-bila.jpg'), type: 'jpeg', quality: 92 });
  await b.close();
})();

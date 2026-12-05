// snapshot chosen times of a comp page: node snap.js page.html outprefix t1 t2 ...
const { chromium } = require('playwright'); const path = require('path');
(async () => {
  const [pg, pre, ...ts] = process.argv.slice(2);
  const b = await chromium.launch({ args: ['--allow-file-access-from-files'] });
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  p.on('pageerror', e => console.error('PAGEERR', e.message)); p.on('console', m => m.type() === 'error' && console.error('PAGE', m.text()));
  await p.goto('file://' + path.resolve(pg)); await p.waitForFunction(() => window.COMP_READY === true);
  for (const t of ts) { await p.evaluate(t => window.renderFrame(t), +t); await p.screenshot({ path: `${pre}_${t}.jpg`, type: 'jpeg', quality: 80 }); }
  await b.close();
})();

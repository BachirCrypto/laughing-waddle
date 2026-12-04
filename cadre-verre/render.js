// Render cadre.html to a PNG at 2x. Usage: node render.js [out.png]
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const out = process.argv[2] || 'cadre-ia.png';
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 941, height: 1672 }, deviceScaleFactor: 2 });
  await page.goto('file://' + path.resolve(__dirname, 'cadre.html'));
  await page.evaluate(() => document.fonts.ready);
  const m = await page.evaluate(() => {
    const c = document.querySelector('.content');
    const kids = [...c.children].map(e => [e.className || e.tagName, Math.round(e.getBoundingClientRect().top), Math.round(e.getBoundingClientRect().bottom)]);
    return { scroll: c.scrollHeight, client: c.clientHeight, kids };
  });
  console.log(JSON.stringify(m));
  await page.screenshot({ path: out });
  await browser.close();
})();

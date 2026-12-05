// Check that top banners / chips / name tags never cover a detected head and never overlap animated cards.
const { chromium } = require('playwright'); const path = require('path'); const fs = require('fs');
(async () => {
  const F = JSON.parse(fs.readFileSync('build/faces_f.json')); const heads = {};
  for (const k in F) heads[k] = F[k].map(([x, y, w, h]) => [x - 0.15 * w, y - 0.45 * h, x + 1.15 * w, y + 1.15 * h]);
  const b = await chromium.launch({ args: ['--allow-file-access-from-files'] });
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  await p.goto('file://' + path.resolve('comp/final.html')); await p.waitForFunction(() => window.COMP_READY === true);
  const INTRO = await p.evaluate(() => window.INTRO);
  const issues = []; const inter = (a, c) => Math.max(0, Math.min(a[2], c[2]) - Math.max(a[0], c[0])) * Math.max(0, Math.min(a[3], c[3]) - Math.max(a[1], c[1]));
  for (const k of Object.keys(heads)) {
    const i = +k, t = INTRO + i / 30;
    const st = await p.evaluate(async t => {
      await window.renderFrame(t);
      const vis = e => { let o = 1, n = e; while (n && n !== document.body) { const cs = getComputedStyle(n); o *= +cs.opacity; if (cs.visibility === 'hidden' || cs.display === 'none') return 0; n = n.parentElement; } return o; };
      const R = e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
      const ui = [...document.querySelectorAll('#badge, #fx > .chip, #fx > .tag')].filter(e => vis(e) > 0.1).map(e => ({ n: e.id || e.className || '', r: R(e), txt: e.textContent.trim().slice(0, 30) }));
      const cards = [...document.querySelectorAll('#fx > .card, #fx > .mcard')].filter(e => vis(e) > 0.1).map(e => ({ r: R(e) }));
      const hidden = +getComputedStyle(document.getElementById('tint')).opacity > 0.3;
      const cs = getComputedStyle(document.getElementById('apush')), ps = new DOMMatrix(cs.transform).a, [ox, oy] = cs.transformOrigin.split(' ').map(parseFloat);
      return { ui, cards, hidden, ps, ox, oy };
    }, t);
    for (const u of st.ui) {
      if (!st.hidden) for (const h of heads[k]) {
        const s = st.ps, X = st.ox, Y = st.oy, hh = [X + (h[0] - X) * s, Y + (h[1] - Y) * s, X + (h[2] - X) * s, Y + (h[3] - Y) * s];
        if (inter(u.r, hh) > 0) issues.push(`t=${t.toFixed(2)} HEAD  ${u.txt} ui=${u.r.map(Math.round)} head=${hh.map(Math.round)}`);
      }
      for (const c of st.cards) if (inter(u.r, c.r) > 0) issues.push(`t=${t.toFixed(2)} CARD  ${u.txt} ui=${u.r.map(Math.round)} card=${c.r.map(Math.round)}`);
    }
  }
  console.log(issues.length + ' issues'); console.log(issues.join('\n'));
  await b.close();
})();

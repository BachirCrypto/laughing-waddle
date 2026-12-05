// Print the composition's sound-effect cue list (window.SFX) and duration as JSON.
const { chromium } = require('playwright'); const path = require('path');
(async () => {
  const b = await chromium.launch({ args: ['--allow-file-access-from-files'] });
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  await p.goto('file://' + path.resolve(process.argv[2])); await p.waitForFunction(() => window.COMP_READY === true);
  console.log(JSON.stringify(await p.evaluate(() => ({ dur: window.COMP_DURATION, intro: window.INTRO, sfx: window.SFX }))));
  await b.close();
})();

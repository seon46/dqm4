// 生成した HTML をブラウザで開き、JS の上限計算が DB（Python の計算結果）と一致するか確かめる。
// 使い方: node tests/app_consistency.js <dqm4.html> <expected.json>
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
(async () => {
  const [html, expectedPath] = process.argv.slice(2);
  const rows = JSON.parse(fs.readFileSync(expectedPath, 'utf8'));
  const browser = await chromium.launch();
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto('file://' + path.resolve(html));
  const bad = await page.evaluate((rows) => {
    const D = window.DQM, out = [], best = {};
    for (const st of D.data.stats) best[st] = D.bestFamilies(st);
    const byId = new Map(D.data.monsters.map(m => [m.id, m]));
    for (const [mid, size, stat, plain, max, maxPlus] of rows) {
      const m = byId.get(mid);
      const p = D.capsFor(m, { size, seikaku: 'まじめ', plus: 0, parents: [], grandparents: [] }).find(r => r.st === stat).cap;
      const b = best[stat];
      const x = D.capsFor(m, { size, seikaku: 'まじめ', plus: maxPlus, parents: b.pa, grandparents: b.gp }).find(r => r.st === stat).cap;
      if (p !== plain || x !== max) out.push([m.n, size, stat, plain, p, max, x]);
      // 一覧の「最大上限」（サイズ指定・性格なし）も cap_max と一致すること
      const lv = D.maxValues(m, size, false).vals[D.data.stats.indexOf(stat)];
      if (lv !== max) out.push(['list', m.n, size, stat, max, lv]);
      // S/Lの高い方・性格込み = max(S, L) + その能力の性格補正の最大
      const both = D.maxValues(m, 'best', true).vals[D.data.stats.indexOf(stat)];
      const s0 = D.maxValues(m, 'S', false).vals[D.data.stats.indexOf(stat)];
      const l0 = D.maxValues(m, 'L', false).vals[D.data.stats.indexOf(stat)];
      if (both !== Math.max(s0, l0) + 200) out.push(['best', m.n, stat, both, s0, l0]);
    }
    return out;
  }, rows);
  await browser.close();
  console.log(JSON.stringify({ checked: rows.length, mismatches: bad.slice(0, 20), errors }));
  process.exit(bad.length || errors.length ? 1 : 0);
})();

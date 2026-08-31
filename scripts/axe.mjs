/**
 * Prístupnosť: axe-core 4.13 vstreknutý do Playwright Chromium.
 *
 * Špecifikácia predpisuje `@axe-core/cli`, ktorý v tomto prostredí nebeží —
 * pnpm neinštaluje jeho chromedriver (preskočený build skript). Engine aj
 * pravidlá sú tie isté, mení sa len to, čo riadi prehliadač.
 *
 * Použitie: node scripts/axe.mjs [/cesta ...]
 */
import { chromium } from 'playwright';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const axePath = require.resolve('axe-core/axe.min.js');
const routes = process.argv.slice(2);

if (routes.length === 0) {
  console.error('Zadaj aspoň jednu cestu, napr. node scripts/axe.mjs / /kontakt');
  process.exit(1);
}

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
let total = 0;

for (const route of routes) {
  await page.goto(`http://localhost:3000${route}`, { waitUntil: 'networkidle' });
  await page.addScriptTag({ path: axePath });
  const result = await page.evaluate(async () =>
    // eslint-disable-next-line no-undef
    await window.axe.run(document, {
      runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice'] },
    }),
  );

  total += result.violations.length;
  if (result.violations.length === 0) {
    console.log(`✓ ${route} — 0 porušení (${result.passes.length} pravidiel prešlo)`);
    continue;
  }
  console.error(`✗ ${route} — ${result.violations.length} porušení`);
  for (const v of result.violations) {
    console.error(`  [${v.impact}] ${v.id}: ${v.help}`);
    for (const node of v.nodes.slice(0, 3)) {
      console.error(`      ${node.target.join(' ')}`);
    }
  }
}

await browser.close();
process.exit(total > 0 ? 1 : 0);

/** Brána fázy 0: /styleguide na 390 a 1440. */
import { chromium } from 'playwright';
import { mkdir } from 'node:fs/promises';

const sizes = [
  { name: 'mobile', width: 390, height: 844 },
  { name: 'desktop', width: 1440, height: 900 },
];

await mkdir('.shots', { recursive: true });
const browser = await chromium.launch();
const problems = [];

for (const size of sizes) {
  const ctx = await browser.newContext({ viewport: size, deviceScaleFactor: 2 });
  const page = await ctx.newPage();
  page.on('console', (m) => m.type() === 'error' && problems.push(`${size.name} console: ${m.text()}`));
  page.on('pageerror', (e) => problems.push(`${size.name} pageerror: ${e}`));

  await page.goto('http://localhost:3000/styleguide', { waitUntil: 'networkidle' });
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth + 1,
  );
  if (overflow) problems.push(`${size.name} /styleguide: horizontal overflow`);
  await page.screenshot({ path: `.shots/${size.name}_styleguide.png`, fullPage: true });
  await ctx.close();
}

await browser.close();
if (problems.length) {
  console.error(problems.join('\n'));
  process.exit(1);
}
console.log('styleguide shots ok');

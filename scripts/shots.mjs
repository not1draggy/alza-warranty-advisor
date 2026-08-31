import { chromium } from 'playwright';
import { mkdir } from 'node:fs/promises';

const routes = ['/', '/co-robit-po-umrti', '/sluzby', '/o-nas', '/kontakt'];
const sizes = [
  { name: 'mobile',  width: 390,  height: 844 },
  { name: 'tablet',  width: 768,  height: 1024 },
  { name: 'desktop', width: 1440, height: 900 },
];

await mkdir('.shots', { recursive: true });
const browser = await chromium.launch();
const problems = [];

for (const size of sizes) {
  const ctx = await browser.newContext({ viewport: size, deviceScaleFactor: 2 });
  const page = await ctx.newPage();
  page.on('console', m => m.type() === 'error' && problems.push(`${size.name} console: ${m.text()}`));
  page.on('pageerror', e => problems.push(`${size.name} pageerror: ${e}`));

  for (const route of routes) {
    await page.goto(`http://localhost:3000${route}`, { waitUntil: 'networkidle' });
    const overflow = await page.evaluate(() =>
      document.documentElement.scrollWidth > window.innerWidth + 1);
    if (overflow) problems.push(`${size.name} ${route}: horizontal overflow`);
    await page.screenshot({
      path: `.shots/${size.name}${route.replaceAll('/', '_') || '_home'}.png`,
      fullPage: true,
    });
  }
  await ctx.close();
}

await browser.close();
if (problems.length) { console.error(problems.join('\n')); process.exit(1); }
console.log('shots ok');

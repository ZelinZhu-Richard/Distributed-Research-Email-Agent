// Styleframe: a 2x capture of the real dashboard for the close-up, then three 1920x1080 frames.
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer';

const here = path.dirname(fileURLToPath(import.meta.url));
const browser = await puppeteer.launch({
  executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  headless: true,
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--hide-scrollbars'],
});
const page = await browser.newPage();
await page.setViewport({ width: 1920, height: 1080, deviceScaleFactor: 2 });
await page.goto('http://127.0.0.1:8765/', { waitUntil: 'networkidle0' });
await page.evaluate(() => [...document.querySelectorAll('.person')].find((b) => b.textContent.includes('Maya')).click());
await new Promise((r) => setTimeout(r, 2500));
await page.mouse.move(5, 1075);
await page.screenshot({ path: path.join(here, 'dashboard-2x.png') });

await page.goto('file://' + path.join(here, 'index.html'));
await page.evaluate(() => document.fonts.ready);
for (const id of ['title', 'letter', 'outro']) {
  const el = await page.$(`#${id}`);
  await el.screenshot({ path: path.join(here, `frame-${id}.jpg`), type: 'jpeg', quality: 85 });
  console.log(`frame-${id}.jpg`);
}
await browser.close();

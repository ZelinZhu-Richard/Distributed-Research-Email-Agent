// Renders the dashboard's own Canvas UI paper and linen (src/web/static/effects.js) as 2x
// textures for the shots that aren't page replicas: title cards and the soft-ask typography.
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import puppeteer from 'puppeteer';

const here = path.dirname(fileURLToPath(import.meta.url));
const effects = await readFile(path.join(here, '../../../src/web/static/effects.js'), 'utf8');
const OUT = path.join(here, '../../public/textures');
const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';

const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: true,
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--hide-scrollbars'],
});
const page = await browser.newPage();
await page.setViewport({ width: 1920, height: 1080, deviceScaleFactor: 2 });

for (const [name, call] of [
  ['paper', "paperSheet(document.getElementById('host'))"],
  ['linen', 'linenDesk()'],
]) {
  await page.setContent(
    '<!doctype html><html><body style="margin:0;background:#e9edf3">' +
      '<div id="host" style="position:relative;isolation:isolate;width:1920px;height:1080px"></div>' +
      '</body></html>',
  );
  await page.addScriptTag({ type: 'module', content: `${effects}\n${call};` });
  await new Promise((r) => setTimeout(r, 1500));
  const ok = await page.evaluate(() => Boolean(document.querySelector('canvas')));
  if (!ok) throw new Error(`${name}: no WebGL canvas`);
  await page.screenshot({ path: path.join(OUT, `${name}.jpg`), type: 'jpeg', quality: 92 });
  console.log(`wrote public/textures/${name}.jpg`);
}
await browser.close();

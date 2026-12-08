// Captures the real dashboard (`python -m src.main ui --demo`) as textures for the promo:
// full-page shots, empty plates, element cut-outs and live-layout.json (page CSS px boxes).
// Adapted from video-shotcraft assets/scripts/capture-template.mjs.
//
// Run with a freshly reset demo database:  node scripts/capture/capture.mjs
//
// Differences from the template, all because of the dashboard's Canvas UI textures:
// - The viewport is resized to the page height before each shot, so the fixed linen canvas
//   covers the whole page (a fullPage screenshot would leave a seam below the first screen).
// - The real mouse never moves: hover states are set with classes, so the paper's cursor
//   light is identical in every state.
// - The page's Content-Security-Policy is bypassed so plates can hide elements with CSS.
// - Full pages are JPEG (the paper and linen grain makes PNGs 7x larger); cut-outs are PNG.

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer';

const BASE = 'http://127.0.0.1:8765';
const here = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.resolve(here, '../../public/textures/live');
const LAYOUT = path.resolve(here, '../../src/live-layout.json');
fs.mkdirSync(OUT, { recursive: true });

const browser = await puppeteer.launch({
  executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  headless: true,
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--hide-scrollbars'],
});
const page = await browser.newPage();
// The dashboard's CSP (style-src 'self') blocks the style tags that hide elements for plates.
// Bypassing it here affects only this capture session.
await page.setBypassCSP(true);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const layout = { pageW: 1920 };

async function viewport(height, dpr) {
  await page.setViewport({ width: 1920, height: Math.ceil(height), deviceScaleFactor: dpr });
  await wait(900); // canvases re-render on resize; margin notes re-place
}

async function fitPage(dpr, minHeight = 1080) {
  await viewport(1080, dpr);
  const h = await page.evaluate(() => document.documentElement.scrollHeight);
  await viewport(Math.max(minHeight, h), dpr);
  return Math.max(minHeight, h);
}

async function shot(name) {
  await page.evaluate(() => document.activeElement?.blur?.());
  await page.screenshot({ path: path.join(OUT, `${name}.jpg`), type: 'jpeg', quality: 93 });
  console.log(`  ${name}.jpg`);
}

async function plate(name, css) {
  await page.evaluate((c) => {
    const s = document.createElement('style');
    s.id = 'plate';
    s.textContent = c;
    document.head.append(s);
  }, css);
  await wait(250);
  await shot(name);
  await page.evaluate(() => document.getElementById('plate')?.remove());
  await wait(250);
}

async function cutout(name, selector, { transparent = false, nth = 0 } = {}) {
  const els = await page.$$(selector);
  const el = els[nth];
  if (!el) throw new Error(`cutout ${name}: no match for ${selector}`);
  await page.evaluate(() => document.activeElement?.blur?.());
  await el.screenshot({ path: path.join(OUT, `${name}.png`), omitBackground: transparent });
  console.log(`  ${name}.png`);
  return box(selector, nth);
}

const box = (selector, nth = 0) =>
  page.evaluate(
    (sel, i) => {
      const e = document.querySelectorAll(sel)[i];
      if (!e) return null;
      const r = e.getBoundingClientRect();
      return { x: r.x + scrollX, y: r.y + scrollY, w: r.width, h: r.height };
    },
    selector,
    nth,
  );

const boxes = (selector) =>
  page.evaluate(
    (sel) =>
      [...document.querySelectorAll(sel)].map((e) => {
        const r = e.getBoundingClientRect();
        return { x: r.x + scrollX, y: r.y + scrollY, w: r.width, h: r.height };
      }),
    selector,
  );

// Each claim as its line boxes (a highlight that wraps is several boxes), with its ref mark.
const claimLines = () =>
  page.evaluate(() =>
    [...document.querySelectorAll('mark.claim')].map((m) => {
      const lines = [...m.getClientRects()].map((r) => ({
        x: r.x + scrollX,
        y: r.y + scrollY,
        w: r.width,
        h: r.height,
      }));
      const ref = m.nextElementSibling?.getBoundingClientRect();
      if (ref && lines.length) lines[lines.length - 1].w = ref.right + scrollX - lines[lines.length - 1].x;
      return { n: Number(m.dataset.n), lines };
    }),
  );

async function open(person) {
  await page.evaluate((who) => {
    [...document.querySelectorAll('.person')].find((b) => b.textContent.includes(who)).click();
  }, person);
  await wait(2600); // highlighter draw and postmark stamp finish
}

const light = (n) =>
  page.evaluate((k) => {
    document.querySelectorAll('.lit').forEach((e) => e.classList.remove('lit'));
    if (k) document.querySelectorAll(`[data-n="${k}"]`).forEach((e) => e.classList.add('lit'));
  }, n);

await page.setViewport({ width: 1920, height: 1080, deviceScaleFactor: 2 });
await page.goto(BASE, { waitUntil: 'networkidle0' });
await page.evaluate(() => document.fonts.ready);
await wait(1500);

// ---- Hero: Maya's letter at 3x (the camera pushes in to ~1.3x) ----
console.log('maya');
await open('Maya Lindqvist');
const mayaH = await fitPage(3);
layout.maya = {
  pageH: mayaH,
  dpr: 3,
  sheet: await box('.sheet'),
  letter: await box('.letter'),
  claims: await claimLines(),
  notes: await boxes('.note'),
  route: await box('.route'),
  list: await box('.list'),
  people: await boxes('.person'),
  head: await box('.head'),
};
await shot('maya');
await plate('maya-plain', '.claim{background:none!important}.ref{visibility:hidden}.note{visibility:hidden}');
await light(2);
await shot('maya-h2');
await light(4);
await shot('maya-h4');
layout.maya.noteCutout = await cutout('maya-note2', '#note-2', { transparent: true });
await light(0);
layout.maya.noteCutout2 = await cutout('maya-note2-plain', '#note-2', { transparent: true });
layout.maya.postmark = await cutout('maya-postmark', '.postmark', { transparent: true });
layout.maya.row = await cutout('maya-row', '.person[aria-current="true"]');
await page.evaluate(() => document.querySelector('#note-4').click());
await wait(900);
layout.maya.drawer = await box('#drawer');
layout.maya.drawerQuote = await box('#quote-4');
await cutout('maya-drawer', '#drawer');
await page.keyboard.press('Escape');
await wait(500);

// ---- Fact-check: Helen's held-back draft ----
console.log('helen');
await open('Helen Ashby');
const helenH = await fitPage(3); // the fact-check pushes in to ~1.5x
layout.helen = {
  pageH: helenH,
  dpr: 3,
  sheet: await box('.sheet'),
  held: await box('.held'),
  flag: await box('.flag'),
  checks: await box('.checks'),
};
await shot('helen');
await plate('helen-plate', '.held{visibility:hidden}.flag{text-decoration:none!important}');
layout.helen.heldCutout = await cutout('helen-held', '.held');

// ---- Checked, then saved: Tomás's checks panel and draft postmark ----
console.log('tomas');
await open('Tomás Okafor');
const tomasH = await fitPage(3); // the check rows are filmed at ~1.5x
layout.tomas = {
  pageH: tomasH,
  dpr: 3,
  sheet: await box('.sheet'),
  checks: await box('.checks'),
  rows: await boxes('.check'),
  postmark: await box('.postmark'),
};
await shot('tomas');
await plate('tomas-plate', '.check{visibility:hidden}.postmark{visibility:hidden}');
layout.tomas.rowCutouts = [];
const rowCount = layout.tomas.rows.length;
for (let i = 0; i < rowCount; i++) {
  layout.tomas.rowCutouts.push(await cutout(`tomas-check${i + 1}`, '.check', { nth: i }));
}
layout.tomas.postmarkCutout = await cutout('tomas-postmark', '.postmark', { transparent: true });

// ---- Add a person: the dialog, empty and filled, then the list with them added ----
console.log('add');
await viewport(1080, 4); // typing is filmed at 2x zoom
await page.evaluate(() => document.getElementById('open-add').click());
await wait(600);
await page.evaluate(() => {
  const f = document.getElementById('add-form');
  f.elements.kind.value = 'professor';
  f.elements.kind.dispatchEvent(new Event('change'));
  f.elements.url.value = 'https://cs.eastlake.example.edu/people/nakamura';
  f.elements.org.value = 'Eastlake University';
  f.elements.title.value = 'Assistant Professor of Statistics';
  f.elements.notes.value = 'Her talk on calibrating forecasts came up in my reading group.';
});
layout.add = {
  pageH: 1080,
  dpr: 4,
  dialog: await box('#add-dialog'),
  name: await box('#add-form input[name="name"]'),
  submit: await box('#add-form button[type="submit"]'),
};
await shot('add-empty');
await page.evaluate(() => {
  document.querySelector('#add-form input[name="name"]').value = 'Iris Nakamura';
});
await viewport(1080, 3);
await page.evaluate(() => document.querySelector('#add-form').requestSubmit());
await wait(700);
layout.add.after = { people: await boxes('.person'), toast: await box('#toast') };
await shot('add-after');

// ---- Route during the sample run: frozen while writing to Ana Sousa ----
console.log('run');
await open('Ana Sousa');
await viewport(1080, 3);
await page.evaluate(() => document.querySelector('#run button').click());
// Each sample step lasts ~1.1s but the page polls every 1.5s, so ask it to refresh often
// (it refreshes on visibilitychange) until the pill shows the moment we want.
const writingToAna = () =>
  page.evaluate(() => {
    document.dispatchEvent(new Event('visibilitychange'));
    return Boolean(document.querySelector('.running .what')?.textContent.includes('Writing to Ana Sousa'));
  });
for (let i = 0; !(await writingToAna()); i++) {
  if (i > 150) throw new Error('never saw "Writing to Ana Sousa"');
  await wait(150);
}
await wait(350);
await page.evaluate(() => {
  for (let i = 0; i < 100000; i++) clearTimeout(i); // stop the page's polling: freeze this state
});
await wait(1200); // the route's bump animation settles
layout.run = {
  pageH: 1080,
  dpr: 3,
  route: await box('.route'),
  stops: await boxes('.route .stop, .route .branch'),
  counts: await boxes('.route .count'),
  pill: await box('.running'),
  people: await boxes('.person'),
  calls: await page.evaluate(() => document.querySelector('.running .calls')?.textContent),
  countValues: await page.evaluate(() =>
    [...document.querySelectorAll('.route .count')].map((e) => e.textContent),
  ),
};
await shot('run');
await plate('run-plate', '.route .count{visibility:hidden}');
// The route travel is filmed at ~2.5x: a 5x crop of just the route strip, with and without
// counts. Chrome caps a screenshot at 8192 device px wide, so it is taken in two halves.
await viewport(1080, 5);
const r = layout.run.route;
const half = (r.w + 16) / 2;
layout.run.routeHi = [0, 1].map((k) => ({ x: r.x - 8 + k * half, y: r.y - 8, w: half, h: r.h + 16, dpr: 5 }));
for (const [suffix, css] of [['', null], ['-plate', '.route .count{visibility:hidden}']]) {
  if (css) {
    await page.evaluate((c) => {
      const s = document.createElement('style');
      s.id = 'plate';
      s.textContent = c;
      document.head.append(s);
    }, css);
    await wait(250);
  }
  for (const [k, b] of layout.run.routeHi.entries()) {
    const clip = { x: b.x, y: b.y, width: b.w, height: b.h };
    await page.screenshot({ path: path.join(OUT, `run-route-hi${k + 1}${suffix}.jpg`), type: 'jpeg', quality: 93, clip });
  }
  await page.evaluate(() => document.getElementById('plate')?.remove());
}
console.log('  run-route-hi{1,2}[-plate].jpg');
await viewport(1080, 3);
layout.run.routeCutout = await cutout('run-route', '.route');
layout.run.pillCutout = await cutout('run-pill', '.running', { transparent: true });

fs.writeFileSync(LAYOUT, JSON.stringify(layout, null, 1));
console.log(`wrote ${path.relative(process.cwd(), LAYOUT)}`);
await browser.close();

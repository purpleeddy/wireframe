// Browser pass over one published file: node shot.mjs --html <file> --out <dir> [--playwright <dir>] [--chrome <exe>]
//   [--widths 1024,1280,1440] [--hash '#page'] [--height 900] [--browser-arg <flag> …]
// Run by `wireframe.py shot` through the configuration; the engine itself starts no browser. Without --playwright,
// playwright-core is loaded from the skill folder (`npm install`); without --chrome, Playwright's own browser runs.
// Chrome runs sandboxed and multi-process unless --browser-arg flags (the configuration's browser_args) say otherwise.
// Writes <out>/shot-<width>.png for each width and <out>/shot.json. Exit 0 clean, 1 problems found, 4 tool failure.
// Network: the context is offline; every request other than the file itself, data: and blob: is aborted and listed.
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

import { launchOptions, loadPlaywright, parseArgs, reveal as revealPage, settle as settlePage } from './browser.mjs';

const SETTLE_MS = 250;
const IMAGE_MS = 1500;

function options(argv) {
  const known = { playwright: '', chrome: '', html: '', out: '', widths: '1024,1280,1440', hash: '', height: '900' };
  const opt = parseArgs(argv, known, ['html', 'out']);
  if (opt.hash && !/^#[\w\-./%~]*$/.test(opt.hash)) throw new Error('--hash takes one "#route"');
  return { ...opt, height: Number(opt.height) };
}

const settle = (page) => settlePage(page, { imageMs: IMAGE_MS, settleMs: SETTLE_MS });
const reveal = (page) => revealPage(page, { imageMs: IMAGE_MS, settleMs: SETTLE_MS });

async function go(page, hash, quick = false) {
  await page.evaluate((h) => {
    if (location.hash === h) location.hash = '#~';      // the same hash again would not route
    location.hash = h;
  }, hash);
  if (quick) await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))));
  else await settle(page);
}

// Sideways overflow of the page, with the elements that reach past its right edge.
function overflow() {
  const root = document.documentElement;
  if (root.scrollWidth <= root.clientWidth) return null;
  const past = [...document.querySelectorAll('body *')]
    .filter((el) => el.getBoundingClientRect().right > root.clientWidth + 0.5)
    .filter((el) => !el.parentElement || el.parentElement.getBoundingClientRect().right <= root.clientWidth + 0.5)
    .slice(0, 5)
    .map((el) => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (el.classList.length ? '.' + [...el.classList].join('.') : ''));
  return { scrollWidth: root.scrollWidth, clientWidth: root.clientWidth, past };
}

// A "#name/arg" link resolves when the router shows page `name` (a single view for "screen") and, with an arg,
// the arg names an element or changes what the page shows.
async function linkResolves(page, href) {
  const [name, ...rest] = decodeURIComponent(href.slice(1)).split('/');
  const arg = rest.join('/');
  if (!name) return true;
  if (name === 'screen') return page.evaluate((id) => WF.screens.has(id), arg);
  const pages = await page.$$eval('#nav a[data-page]', (as) => as.map((a) => a.dataset.page));
  if (!pages.includes(name)) return page.evaluate((id) => Boolean(document.getElementById(id)), href.slice(1));
  await go(page, '#' + name, true);
  const bare = await page.$eval('#app', (app) => app.innerHTML);
  await go(page, href, true);
  return page.evaluate(({ name, arg, bare }) => {
    const active = document.querySelector('#nav a.active');
    if (!active || active.dataset.page !== name) return false;
    if (!arg) return true;
    const app = document.getElementById('app');
    const named = document.getElementById(arg);
    return Boolean(named && app.contains(named)) || app.innerHTML !== bare;
  }, { name, arg, bare });
}

async function main() {
  const opt = options(process.argv.slice(2));
  const { chromium } = loadPlaywright(opt.playwright);
  const file = fs.realpathSync(opt.html);
  const url = pathToFileURL(file).href;
  fs.mkdirSync(opt.out, { recursive: true });
  const report = { browser: '', file: path.basename(file), hash: opt.hash, widths: opt.widths, shots: [],
                   console: [], pageerrors: [], overflow: [], links: { checked: 0, broken: [] }, blocked: [] };
  const browser = await chromium.launch(launchOptions({ chrome: opt.chrome, browserArgs: opt.browserArgs,
                                                        extra: ['--host-resolver-rules=MAP * ~NOTFOUND'] }));
  try {
    report.browser = browser.version();
    const context = await browser.newContext({ viewport: { width: opt.widths[0], height: opt.height }, offline: true,
                                               serviceWorkers: 'block' });
    await context.route('**/*', (route) => {
      const u = route.request().url();
      if (u.split('#')[0] === url || u.startsWith('data:') || u.startsWith('blob:')) return route.continue();
      report.blocked.push(u.slice(0, 200));
      return route.abort();
    });
    await context.routeWebSocket(/.*/, (ws) => { report.blocked.push(ws.url().slice(0, 200)); ws.close(); });
    const listen = (page, where) => {
      page.on('console', (m) => { if (m.type() === 'error') report.console.push(`${where}: ${m.text().slice(0, 300)}`); });
      page.on('pageerror', (e) => report.pageerrors.push(`${where}: ${String(e.message || e).slice(0, 300)}`));
    };
    for (const width of opt.widths) {
      const page = await context.newPage();
      listen(page, String(width));
      await page.setViewportSize({ width, height: opt.height });
      await page.goto(url + opt.hash, { waitUntil: 'load', timeout: 30000 });
      await settle(page);
      await reveal(page);
      const name = `shot-${width}.png`;
      await page.screenshot({ path: path.join(opt.out, name), fullPage: true, animations: 'disabled', caret: 'hide' });
      report.shots.push({ width, file: name, height: await page.evaluate(() => document.documentElement.scrollHeight) });
      const pages = await page.$$eval('#nav a[data-page]', (as) => as.map((a) => '#' + a.dataset.page));
      for (const hash of opt.hash ? [opt.hash, ...pages.filter((h) => h !== opt.hash)] : pages) {
        if (hash !== opt.hash) await go(page, hash);
        const wide = await page.evaluate(overflow);
        if (wide) report.overflow.push({ width, hash, ...wide });
      }
      await page.close();
    }
    // Links are the same at every width: collected once from every page, then followed one by one.
    const page = await context.newPage();
    listen(page, 'links');
    await page.goto(url, { waitUntil: 'load', timeout: 30000 });
    await settle(page);
    const found = new Map();
    for (const hash of await page.$$eval('#nav a[data-page]', (as) => as.map((a) => '#' + a.dataset.page))) {
      await go(page, hash, true);
      for (const href of await page.$$eval('a[href^="#"]', (as) => as.map((a) => a.getAttribute('href')))) {
        if (!found.has(href)) found.set(href, hash);
      }
    }
    for (const [href, on] of found) {
      report.links.checked += 1;
      if (!(await linkResolves(page, href))) report.links.broken.push({ href, on });
    }
    await page.close();
  } finally {
    await browser.close();
  }
  fs.writeFileSync(path.join(opt.out, 'shot.json'), JSON.stringify(report, null, 1) + '\n');
  const problems = report.console.length + report.pageerrors.length + report.overflow.length + report.links.broken.length + report.blocked.length;
  process.exitCode = problems ? 1 : 0;
}

main().catch((error) => {
  console.error(`failed: ${String(error.message || error).split('\n')[0]}`);
  process.exitCode = 4;
});

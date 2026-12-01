// What shot.mjs and capture.mjs share: their arguments, loading playwright-core, the browser launch, and waiting for a
// page to settle. Importing this file runs nothing.
import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const SKILL_DIR = path.dirname(path.dirname(fileURLToPath(import.meta.url)));

// `--key value` pairs. `known` holds each key with its default; `--browser-arg` may come many times and is gathered
// into `browserArgs`. A bad argument is thrown as `new Fail(message)`.
export function parseArgs(argv, known, required, Fail = Error) {
  const opt = { ...known };
  const browserArgs = [];
  for (let i = 0; i < argv.length; i += 2) {
    const key = argv[i].replace(/^--/, '');
    if (!argv[i].startsWith('--') || !(key in known || key === 'browser-arg') || i + 1 >= argv.length) {
      throw new Fail(`unknown or incomplete argument ${argv[i]}`);
    }
    if (key === 'browser-arg') {
      if (!argv[i + 1].startsWith('--')) throw new Fail('--browser-arg takes one Chrome flag starting with "--"');
      browserArgs.push(argv[i + 1]);
    } else {
      opt[key] = argv[i + 1];
    }
  }
  for (const key of required) if (!opt[key]) throw new Fail(`--${key} is required`);
  const widths = String(opt.widths).split(',').map(Number);
  if (!widths.length || widths.some((w) => !Number.isInteger(w) || w < 320 || w > 3840)) throw new Fail('--widths takes whole numbers 320-3840');
  return { ...opt, widths, browserArgs };
}

// playwright-core as Node finds it from `dir` (default: this skill folder, after `npm install`).
export function loadPlaywright(dir) {
  const from = dir || SKILL_DIR;
  try {
    return createRequire(path.join(from, 'package.json'))('playwright-core');
  } catch (error) {
    throw new Error(`playwright-core is not installed for ${from}: run "npm install" in ${SKILL_DIR}, or pass --playwright <folder> (${error.code || error.message})`);
  }
}

// Launch options. Chrome runs sandboxed and multi-process unless the configuration's browser flags say otherwise
// (`--no-sandbox` turns Playwright's sandbox switch off too). Without --chrome, Playwright's own browser is used.
export function launchOptions({ chrome, browserArgs, extra = [], proxy }) {
  const args = [...browserArgs, '--force-color-profile=srgb', ...extra];
  const options = { headless: true, chromiumSandbox: !browserArgs.includes('--no-sandbox'), args };
  if (chrome) options.executablePath = chrome;
  if (proxy) options.proxy = proxy;
  return options;
}

// With --single-process a browser holds one context only, so each context then needs a browser of its own.
export function oneContextPerBrowser(browserArgs) {
  return browserArgs.includes('--single-process');
}

// Wait until fonts, images and two frames of layout have settled. A lazy image out of view never loads, so the wait
// for images is capped. `quiet` swallows a page that navigated or closed meanwhile.
export async function settle(page, { imageMs, settleMs, quiet = false }) {
  const waiting = page.evaluate(async (cap) => {
    await document.fonts.ready;
    const images = Promise.all([...document.images].map((img) => (img.complete ? null : img.decode().catch(() => null))));
    await Promise.race([images, new Promise((done) => setTimeout(done, cap))]);
    await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
  }, imageMs);
  await (quiet ? waiting.catch(() => null) : waiting);
  await page.waitForTimeout(settleMs);
}

// Scroll through the page once (up to `limit` px when given) so lazy blocks and images load, then settle.
export async function reveal(page, { limit = null, pauseMs = 0, quiet = false, ...timing }) {
  const scrolling = page.evaluate(async ({ limit, pauseMs }) => {
    const frame = () => new Promise((done) => {
      const two = () => requestAnimationFrame(() => requestAnimationFrame(done));
      if (pauseMs) setTimeout(two, pauseMs); else two();
    });
    const end = () => (limit === null ? document.documentElement.scrollHeight : Math.min(document.documentElement.scrollHeight, limit));
    for (let y = 0; y < end(); y += innerHeight) {          // read again each step: lazy blocks make the page grow
      scrollTo(0, y);
      await frame();
    }
    scrollTo(0, 0);
  }, { limit, pauseMs });
  await (quiet ? scrolling.catch(() => null) : scrolling);
  await settle(page, { ...timing, quiet });
}

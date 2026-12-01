// Capture of one public page for a clone draft: node capture.mjs --url <http(s) url> --out <dir> [--playwright <dir>]
//   [--chrome <exe>] [--widths 1440,390] [--max-height 10000] [--timeout 30000] [--locale en-US]
//   [--require-proxy true] [--browser-arg <flag> …] [--fixture <file.html>]
// Run by `wireframe.py capture` through the configuration; the engine itself starts no browser. Without --playwright,
// playwright-core is loaded from the skill folder (`npm install`); without --chrome, Playwright's own browser runs.
// Chrome runs sandboxed and multi-process unless --browser-arg flags (the configuration's browser_args) say otherwise.
// Writes <out>/capture-<width>.png (full page, cut at --max-height) for each width and <out>/outline.json: the visible
// blocks of each width with role, tag, box, order, nesting (bounded depth), short labels, list lengths, inputs and
// image slots. A width under 600 is opened as a phone (touch, phone user agent). --locale sets Accept-Language.
// Addresses (egress.mjs): http and https only; local names and non-public addresses are refused, also as what a name
// resolves to. Every connection the browser makes (pages, frames, images, scripts, preconnects, the redirects the
// browser follows) goes through an egress proxy in this process, which resolves each name once, refuses a non-public
// answer and connects to the address it checked; with HTTPS_PROXY or HTTP_PROXY set it chains through that proxy,
// tunnelling to the host name (the upstream proxy resolves it and its allow list decides). ALL_PROXY is not read.
// WebRTC is kept off the network outside the proxy. The page's own load is also stepped here one redirect at a time
// (an allowed step is opened anew, at most 10 in a row; a refused step exits 2, an 11th redirect exits 3), a frame
// load that answers with a redirect is blocked, and the address the page lands on is checked again after loading.
// --require-proxy true: refuse to run unless HTTPS_PROXY or HTTP_PROXY is set (not with --fixture).
// --fixture: eval fixtures only. The page at --url is answered from that local file, every other request is
// aborted and no proxy or name lookup is used, so the run never leaves the machine.
// Exit 0 captured, 2 refused (arguments or address), 3 the page could not be opened (name, network, timeout or
// HTTP status 400 and above), 4 tool failure.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { launchOptions, loadPlaywright, oneContextPerBrowser, parseArgs, reveal as revealPage, settle as settlePage } from './browser.mjs';
import { addressRefused, bareHost, createEgressProxy, hostAllowed, makeChecker, upstreamFromEnv } from './egress.mjs';

const SETTLE_MS = 400;
const IMAGE_MS = 2000;
const IDLE_MS = 8000;
const RUN_MS = 240000;          // the whole run; wireframe.py waits a little longer
const MAX_DEPTH = 8;            // levels of nesting kept; deeper blocks are summed up in their parent
const MAX_NODES = 1200;         // blocks kept per width
const TEXT = 60;                // characters kept of a label
const PHONE_BELOW = 600;
const MAX_REDIRECTS = 10;       // redirects in a row followed for the page's own load

class Refused extends Error {}
class NotOpened extends Error {}

// Flags that would take the browser's traffic or name lookups away from the egress proxy, or loosen the page's
// isolation: refused in --browser-arg.
const UNSAFE_FLAG = /^--(?:proxy-|no-proxy-server|host-resolver-rules|host-rules|force-webrtc-ip-handling-policy|webrtc-|disable-web-security|remote-debugging-|user-data-dir|load-extension|disable-site-isolation|ignore-certificate-errors|[\w-]*cmd-prefix|[\w-]*launcher|browser-subprocess-path)/;

function options(argv) {
  const known = { playwright: '', chrome: '', url: '', out: '', widths: '1440,390', 'max-height': '10000', timeout: '30000', fixture: '',
                  locale: 'en-US', 'require-proxy': 'false' };
  const opt = parseArgs(argv, known, ['url', 'out'], Refused);
  const maxHeight = Number(opt['max-height']);
  const timeout = Number(opt.timeout);
  if (!Number.isInteger(maxHeight) || maxHeight < 1000 || maxHeight > 30000) throw new Refused('--max-height takes a whole number 1000-30000');
  if (!Number.isInteger(timeout) || timeout < 5000 || timeout > 120000) throw new Refused('--timeout takes milliseconds 5000-120000');
  if (!/^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$/.test(opt.locale)) throw new Refused('--locale takes a language tag such as en-US');
  if (!['true', 'false'].includes(opt['require-proxy'])) throw new Refused('--require-proxy takes true or false');
  const unsafe = opt.browserArgs.find((flag) => UNSAFE_FLAG.test(flag));
  if (unsafe) throw new Refused(`--browser-arg ${unsafe} would bypass the egress proxy or the page's isolation`);
  return { ...opt, maxHeight, timeout, requireProxy: opt['require-proxy'] === 'true' };
}

function inMainFrame(request) {
  try { return !request.frame().parentFrame(); } catch { return false; }
}

// route.fetch without following redirects. Some servers close the connection right after the body, and the fetch
// then fails now and then with "aborted" although the answer was whole; a GET or HEAD is asked again (up to 3 tries).
const CUT_OFF = /aborted|ECONNRESET|socket hang up/;
async function fetchStep(route, request, timeout) {
  const again = ['GET', 'HEAD'].includes(request.method());
  for (let attempt = 1; ; attempt += 1) {
    try {
      return await route.fetch({ maxRedirects: 0, timeout });
    } catch (error) {
      if (!again || attempt >= 3 || !CUT_OFF.test(String(error.message || error))) throw error;
    }
  }
}

// The request guard of one browser context (not used with --fixture). Every request is checked before it leaves,
// with the same once-per-name answers (`check`) the egress proxy connects by.
// Page and frame loads are fetched here without following redirects (Playwright does not route the next request of
// a redirect the browser follows). When the page's own load answers with a redirect, the next address is checked
// (name lookup included), the load is aborted and `state.next` holds the address for openPage to open anew, so it
// comes through this guard again; a refused step sets `state.refused`. A frame load that redirects is blocked.
function requestGuard({ check, timeout, state, blocked }) {
  return async (route) => {
    const request = route.request();
    const u = request.url();
    if (u.startsWith('data:') || u.startsWith('blob:')) return route.continue();
    const navigation = request.isNavigationRequest();
    const own = navigation && inMainFrame(request);
    const bad = await addressRefused(u, check);
    if (bad) {
      blocked(u);
      if (own && !state.refused && !state.notOpened) {
        if (bad.startsWith('NOTFOUND')) state.notOpened = bad.slice(9);
        else state.refused = bad;
      }
      return route.abort('blockedbyclient');
    }
    if (!navigation) return route.continue();
    let response;
    try {
      response = await fetchStep(route, request, timeout);
    } catch (error) {
      if (own && !state.notOpened) state.notOpened = String(error.message || error).split('\n')[0];
      return route.abort('failed');
    }
    const location = response.headers().location;
    if (response.status() >= 300 && response.status() < 400 && location) {
      await response.dispose().catch(() => null);
      let next = '';
      try { next = new URL(location, u).href; } catch { /* refused below */ }
      if (!own) {
        blocked(next || location);
        return route.abort('blockedbyclient');
      }
      const why = next ? await addressRefused(next, check) : 'the redirect has no valid address';
      if (why) {
        blocked(next || location);
        if (!state.refused && !state.notOpened) {
          if (why.startsWith('NOTFOUND')) state.notOpened = why.slice(9);
          else state.refused = `redirected to ${(next || location).slice(0, 120)}: ${why}`;
        }
        return route.abort('blockedbyclient');
      }
      state.next = next;
      return route.abort('aborted');
    }
    return route.fulfill({ response });
  };
}

// Opens the page's own load step by step: each allowed redirect the guard stopped is opened anew (at most
// MAX_REDIRECTS in a row). Throws Refused (exit 2) or NotOpened (exit 3).
async function openPage(page, url, state, timeout) {
  let address = url;
  for (let hop = 0; ; hop += 1) {
    Object.assign(state, { next: '', refused: '', notOpened: '' });
    let response = null;
    let failure = '';
    try {
      response = await page.goto(address, { waitUntil: 'domcontentloaded', timeout });
    } catch (error) {
      failure = String(error.message || error).split('\n')[0];
    }
    if (state.refused) throw new Refused(state.refused);
    if (state.next) {
      if (hop >= MAX_REDIRECTS) throw new NotOpened(`more than ${MAX_REDIRECTS} redirects`);
      address = state.next;
      continue;
    }
    if (state.notOpened) throw new NotOpened(state.notOpened);
    if (failure) throw new NotOpened(failure);
    return response;
  }
}

// ---- the page --------------------------------------------------------------------------------------------------

const settle = (page) => settlePage(page, { imageMs: IMAGE_MS, settleMs: SETTLE_MS, quiet: true });
// Scroll through the page once (up to the height kept) so lazy blocks and images load.
const reveal = (page, maxHeight) => revealPage(page, { limit: maxHeight, pauseMs: 60, imageMs: IMAGE_MS, settleMs: SETTLE_MS, quiet: true });

// Runs in the page. Returns the outline of the visible blocks.
function outline({ MAX_DEPTH, MAX_NODES, TEXT }) {
  const SKIP = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'META', 'LINK', 'BR', 'HEAD', 'TITLE', 'BASE']);
  const LANDMARK = { HEADER: 'header', NAV: 'nav', MAIN: 'main', FOOTER: 'footer', ASIDE: 'aside', FORM: 'form',
                     SECTION: 'section', ARTICLE: 'article', DIALOG: 'dialog', TABLE: 'table' };
  const ROLE = { banner: 'header', navigation: 'nav', main: 'main', contentinfo: 'footer', complementary: 'aside',
                 search: 'search', form: 'form', region: 'section', article: 'article', dialog: 'dialog', tablist: 'tabs',
                 tab: 'tab', menu: 'menu', menubar: 'menu', list: 'list', listitem: 'item', button: 'button', link: 'link',
                 heading: 'heading', img: 'image', textbox: 'input', searchbox: 'input', combobox: 'input', table: 'table' };
  const sy = scrollY, sx = scrollX;
  let count = 0, truncated = false;
  const clean = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const cut = (s) => { s = clean(s); return s.length > TEXT ? s.slice(0, TEXT - 1) + '…' : s; };
  const box = (r) => [Math.round(r.left + sx), Math.round(r.top + sy), Math.round(r.width), Math.round(r.height)];
  const visible = (el, r) => {
    if (r.width < 4 || r.height < 4) return false;
    const st = getComputedStyle(el);
    return st.display !== 'none' && st.visibility !== 'hidden' && Number(st.opacity) > 0.05;
  };
  const ownText = (el) => clean([...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join(' '));
  const label = (el) => cut(el.getAttribute('aria-label') || el.innerText || el.getAttribute('title') || el.getAttribute('alt') || el.value || '');

  function role(el) {
    const tag = el.tagName;
    const aria = (el.getAttribute('role') || '').split(' ')[0];
    if (/^H[1-6]$/.test(tag)) return 'heading';
    if (tag === 'A' && el.hasAttribute('href')) return 'link';
    if (tag === 'BUTTON' || (tag === 'INPUT' && /^(button|submit|reset|image)$/i.test(el.type))) return 'button';
    if (tag === 'INPUT' || tag === 'SELECT' || tag === 'TEXTAREA') return 'input';
    if (['IMG', 'SVG', 'PICTURE', 'VIDEO', 'CANVAS', 'IFRAME', 'OBJECT', 'EMBED'].includes(tag)) return 'image';
    if (aria && ROLE[aria]) return ROLE[aria];
    if (tag === 'UL' || tag === 'OL' || tag === 'DL') return 'list';
    if (tag === 'LI') return 'item';
    if (LANDMARK[tag]) return LANDMARK[tag];
    if (tag === 'LABEL') return 'text';
    const bg = getComputedStyle(el).backgroundImage;
    if (bg && bg !== 'none' && !clean(el.innerText)) return 'image';
    if (!el.children.length && clean(el.innerText)) return 'text';
    if (ownText(el) && [...el.children].every((c) => ['B', 'STRONG', 'EM', 'I', 'SPAN', 'SMALL', 'MARK', 'SUP', 'SUB'].includes(c.tagName))) return 'text';
    return 'block';
  }

  // How the children sit: one line, one column, or a grid of n columns.
  function arrangement(kids) {
    if (kids.length < 2) return undefined;
    const top = Math.max(...kids.map((k) => k.box[1])), bottom = Math.min(...kids.map((k) => k.box[1] + k.box[3]));
    if (top < bottom) return 'row';                                     // every child shares one horizontal band
    const left = Math.max(...kids.map((k) => k.box[0])), right = Math.min(...kids.map((k) => k.box[0] + k.box[2]));
    if (left < right) return 'col';                                    // every child shares one vertical band
    const [, y, , h] = kids[0].box;
    const perLine = kids.filter((k) => k.box[1] < y + h && k.box[1] + k.box[3] > y).length;
    return perLine > 1 ? `grid ${perLine}` : 'mixed';
  }

  function firstText(n) {
    if (n.text) return n.text;
    for (const k of n.kids || []) {
      const t = firstText(k);
      if (t) return t;
    }
    return '';
  }

  // Every text of one repeated block, in order (heading, counts, button): what clone-check compares with src/.
  function allTexts(n, out = []) {
    for (const t of [n.text, n.placeholder, n.alt]) if (t && out.length < 8) out.push(t);
    for (const k of n.kids || []) if (out.length < 8) allTexts(k, out);
    return out;
  }

  function signature(n) {
    return [n.role, n.tag, (n.kids || []).map((k) => k.role).join(',')].join('|');
  }

  // Runs of three or more siblings with one shape become one node with `repeat`.
  function fold(kids) {
    const out = [];
    for (let i = 0; i < kids.length;) {
      let j = i + 1;
      while (j < kids.length && signature(kids[j]) === signature(kids[i])) j += 1;
      if (j - i >= 3) {
        const first = kids[i], last = kids[j - 1];
        const x0 = Math.min(...kids.slice(i, j).map((k) => k.box[0])), y0 = Math.min(...kids.slice(i, j).map((k) => k.box[1]));
        const x1 = Math.max(...kids.slice(i, j).map((k) => k.box[0] + k.box[2])), y1 = Math.max(...kids.slice(i, j).map((k) => k.box[1] + k.box[3]));
        out.push({ ...first, repeat: j - i, span: [x0, y0, x1 - x0, y1 - y0],
                   labels: kids.slice(i, j).map(firstText).filter(Boolean).slice(0, 12),
                   texts: kids.slice(i, j).slice(0, 12).map((k) => allTexts(k)),
                   last_box: last.box });
      } else {
        out.push(...kids.slice(i, j));
      }
      i = j;
    }
    return out;
  }

  function walk(el, depth) {
    if (SKIP.has(el.tagName)) return null;
    const r = el.getBoundingClientRect();
    if (!visible(el, r)) {
      // a hidden wrapper can still hold fixed or absolute blocks; look one level in
      if (getComputedStyle(el).display === 'contents') return { contents: [...el.children].map((c) => walk(c, depth)).filter(Boolean) };
      return null;
    }
    const kind = role(el);
    const node = { role: kind, tag: el.tagName.toLowerCase(), box: box(r) };
    if (count >= MAX_NODES) { truncated = true; return null; }
    count += 1;
    node.n = count;
    if (kind === 'heading') node.level = Number(el.tagName[1]) || undefined;
    if (['heading', 'link', 'button', 'text', 'tab', 'item'].includes(kind) && (kind !== 'item' || !el.children.length)) {
      const t = label(el);
      if (t) node.text = t;
    }
    if (kind === 'input') {
      node.type = el.tagName === 'SELECT' ? 'select' : el.tagName === 'TEXTAREA' ? 'textarea' : (el.type || 'text');
      const ph = el.getAttribute('placeholder');
      if (ph) node.placeholder = cut(ph);
      const named = el.getAttribute('aria-label') || (el.labels && el.labels[0] && el.labels[0].innerText);
      if (named) node.label = cut(named);
      if (el.tagName === 'SELECT') node.options = el.options.length;
      return node;
    }
    if (kind === 'image') {
      const alt = el.getAttribute('alt') || el.getAttribute('aria-label');
      if (alt) node.alt = cut(alt);
      return node;
    }
    if (['link', 'button', 'text'].includes(kind) && !el.querySelector('img,svg,picture,[role=img],h1,h2,h3,h4,h5,h6,ul,ol,input,button')) return node;
    if (depth >= MAX_DEPTH) {
      node.deeper = el.querySelectorAll('*').length;
      const words = cut(el.innerText);
      if (words) node.text = words;
      return node;
    }
    let kids = [];
    for (const c of el.children) {
      const k = walk(c, depth + 1);
      if (!k) continue;
      if (k.contents) kids.push(...k.contents); else kids.push(k);
    }
    // A plain wrapper with one child of about its own size says nothing: keep the child.
    if (kind === 'block' && kids.length === 1 && Math.abs(kids[0].box[2] - node.box[2]) < 8 && Math.abs(kids[0].box[3] - node.box[3]) < 8) {
      return kids[0];
    }
    if (kind === 'block' && !kids.length) {
      const t = label(el);
      if (!t) return null;
      node.role = 'text';
      node.text = t;
      return node;
    }
    if (kind === 'list') node.items = [...el.children].filter((c) => c.tagName === 'LI' || c.getAttribute('role') === 'listitem' || c.tagName === 'DT').length;
    const folded = fold(kids);
    if (folded.length) node.kids = folded;
    const how = arrangement(kids);
    if (how) node.layout = how;
    return node;
  }

  const root = walk(document.body, 0) || { role: 'block', tag: 'body', box: [0, 0, innerWidth, 0] };
  const fixed = [...document.querySelectorAll('body *')].filter((el) => ['fixed', 'sticky'].includes(getComputedStyle(el).position))
    .map((el) => ({ tag: el.tagName.toLowerCase(), position: getComputedStyle(el).position, box: box(el.getBoundingClientRect()) }))
    .filter((f) => f.box[2] >= 40 && f.box[3] >= 20).slice(0, 10);
  const password = [...document.querySelectorAll('input[type=password]')].some((el) => visible(el, el.getBoundingClientRect()));
  return { tree: root, nodes: count, truncated, fixed, password_field: password,
           height: document.documentElement.scrollHeight, title: cut(document.title) };
}

// ---- run -------------------------------------------------------------------------------------------------------

// Run in every page before its own scripts: a capture makes no peer connections (WebRTC could reach the network
// around the proxy; the Chrome flag below closes the same door from the browser's side).
const NO_WEBRTC = `for (const name of ['RTCPeerConnection', 'webkitRTCPeerConnection', 'RTCDataChannel', 'RTCIceCandidate']) {
  try { Object.defineProperty(globalThis, name, { value: undefined, writable: false, configurable: false }); } catch {}
}`;
const WEBRTC_FLAG = '--force-webrtc-ip-handling-policy=disable_non_proxied_udp';

async function main(env = process.env) {
  const opt = options(process.argv.slice(2));
  const fixture = opt.fixture ? fs.realpathSync(opt.fixture) : '';
  const why = hostAllowed(opt.url);
  if (why) throw new Refused(why);
  const target = new URL(opt.url);
  const upstream = fixture ? null : upstreamFromEnv(env);
  if (!fixture && opt.requireProxy && !upstream) {
    throw new Refused('no proxy: the configuration requires one (require_proxy), and neither HTTPS_PROXY nor HTTP_PROXY names an http proxy');
  }
  const check = makeChecker({ proxied: Boolean(upstream) });
  if (!fixture) {
    const found = await addressRefused(opt.url, check);
    if (found.startsWith('NOTFOUND')) throw new NotOpened(found.slice(9));
    if (found) throw new Refused(found);
  }
  const lib = loadPlaywright(opt.playwright);
  fs.mkdirSync(opt.out, { recursive: true });
  const report = { tool: 'capture.mjs', url: opt.url, final_url: '', status: 0, title: '', captured_at: new Date().toISOString(),
                   browser: '', fixture: Boolean(fixture), proxy: Boolean(upstream), egress_proxy: !fixture, locale: opt.locale, views: [],
                   signals: { password_field: false, other_host: false }, blocked: [], blocked_count: 0 };
  const blocked = (u) => {
    report.blocked_count += 1;
    if (report.blocked.length < 40) report.blocked.push(String(u).slice(0, 160));
  };
  let egress = null;
  let proxy = null;
  if (!fixture) {
    egress = createEgressProxy({ check, upstream, onBlocked: (u) => blocked(u) });
    proxy = { server: `http://127.0.0.1:${await egress.listen()}`, bypass: '<-loopback>' };     // loopback goes through it too
  }
  const extra = fixture ? ['--host-resolver-rules=MAP * ~NOTFOUND', WEBRTC_FLAG]
    : ['--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1', WEBRTC_FLAG];        // the browser resolves no name itself
  const launch = launchOptions({ chrome: opt.chrome, browserArgs: opt.browserArgs, extra, proxy });
  const page0 = target.href.split('#')[0];
  const single = oneContextPerBrowser(opt.browserArgs);
  let shared = null;
  try {
    for (const width of opt.widths) {
      await captureWidth({ lib, single, width, opt, fixture, page0, target, check, report, blocked,
                           browserFor: async () => {
                             if (single) return lib.chromium.launch(launch);
                             shared ||= await lib.chromium.launch(launch);
                             return shared;
                           } });
    }
  } finally {
    if (shared) await shared.close();
    if (egress) await egress.close();
  }
  fs.writeFileSync(path.join(opt.out, 'outline.json'), JSON.stringify(report, null, 1) + '\n');
}

// One width: its own context (and with --single-process its own browser), opened, outlined and photographed.
async function captureWidth({ lib, single, width, opt, fixture, page0, target, check, report, blocked, browserFor }) {
  const browser = await browserFor();
  let context = null;
  try {
    report.browser = browser.version();
    const phone = width < PHONE_BELOW;
    const device = phone ? lib.devices['iPhone 13'] : null;
    context = await browser.newContext({
      viewport: { width, height: phone ? 844 : 900 }, deviceScaleFactor: 1, serviceWorkers: 'block', acceptDownloads: false,
      ...(device ? { userAgent: device.userAgent, isMobile: true, hasTouch: true } : {}), locale: opt.locale });
    await context.addInitScript(NO_WEBRTC);
    const state = { next: '', refused: '', notOpened: '' };
    if (fixture) {
      await context.route('**/*', async (route) => {
        const u = route.request().url();
        if (u.startsWith('data:') || u.startsWith('blob:')) return route.continue();
        if (u.split('#')[0] === page0) return route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: fs.readFileSync(fixture) });
        blocked(u);
        return route.abort();
      });
    } else {
      await context.route('**/*', requestGuard({ check, timeout: opt.timeout, state, blocked }));
    }
    await context.routeWebSocket(/.*/, (ws) => { report.blocked_count += 1; ws.close(); });
    const page = await context.newPage();
    // Each width opens the address on its own, so a redirect that only the phone gets is stepped the same way.
    const response = await openPage(page, opt.url, state, opt.timeout);
    if (!response) throw new NotOpened('no response');
    if (response.status() >= 400) throw new NotOpened(`HTTP ${response.status()}`);
    await page.waitForLoadState('load', { timeout: IDLE_MS }).catch(() => null);
    await page.waitForLoadState('networkidle', { timeout: IDLE_MS }).catch(() => null);
    // Second line of defence: the address the page landed on, name lookup included.
    const landed = page.url();
    const bad = fixture ? hostAllowed(landed) : await addressRefused(landed, check);
    if (bad && !bad.startsWith('NOTFOUND')) throw new Refused(`landed on ${landed.slice(0, 120)}: ${bad}`);
    if (bareHost(new URL(landed).hostname) !== bareHost(target.hostname)) report.signals.other_host = true;
    await settle(page);
    await reveal(page, opt.maxHeight);
    const seen = await page.evaluate(outline, { MAX_DEPTH, MAX_NODES, TEXT });
    const name = `capture-${width}.png`;
    const cutAt = Math.min(seen.height, opt.maxHeight);
    await page.screenshot({ path: path.join(opt.out, name), fullPage: true, animations: 'disabled', caret: 'hide',
                            clip: { x: 0, y: 0, width, height: Math.max(cutAt, 1) } });
    if (!report.final_url) {
      report.final_url = landed;
      report.status = response.status();
      report.title = seen.title;
    }
    report.signals.password_field ||= seen.password_field;
    report.views.push({ width, phone, screenshot: name, page_height: seen.height, shot_height: cutAt, cut: seen.height > cutAt,
                        nodes: seen.nodes, truncated: seen.truncated, fixed: seen.fixed, tree: seen.tree });
  } finally {
    if (single) await browser.close();
    else if (context) await context.close();
  }
}

// Exported for capture.test.mjs; importing this file runs nothing.
export { Refused, NotOpened, MAX_REDIRECTS, UNSAFE_FLAG, options, requestGuard, openPage };
export { addressPublic, addressRefused, bareHost, createEgressProxy, hostAllowed, makeChecker, upstreamFromEnv } from './egress.mjs';

const started = Boolean(process.argv[1]) && (() => {
  try { return fs.realpathSync(process.argv[1]) === fs.realpathSync(fileURLToPath(import.meta.url)); } catch { return false; }
})();
if (started) {
  const timer = setTimeout(() => {
    console.error(`not opened: the capture took longer than ${RUN_MS / 1000}s`);
    process.exit(3);
  }, RUN_MS);
  main().then(() => { process.exitCode = 0; }, (error) => {
    const line = String(error.message || error).split('\n')[0];
    if (error instanceof Refused) { console.error(`refused: ${line}`); process.exitCode = 2; }
    else if (error instanceof NotOpened) { console.error(`not opened: ${line}`); process.exitCode = 3; }
    else { console.error(`failed: ${line}`); process.exitCode = 4; }
  }).finally(() => clearTimeout(timer));
}

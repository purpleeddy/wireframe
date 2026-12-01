// Tests of the capture guards: node --test scripts/capture.test.mjs
// Nothing here leaves the machine: names are answered by an injected resolver and every "public" connection is
// redirected to a server on 127.0.0.1 that records what it was asked for.
// The browser test runs only when WF_TEST_PLAYWRIGHT names a folder that holds playwright-core (and WF_TEST_CHROME a
// browser, WF_TEST_BROWSER_ARGS extra flags separated by spaces, when needed).
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import http from 'node:http';
import net from 'node:net';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

import {
  MAX_REDIRECTS, Refused, UNSAFE_FLAG, addressPublic, addressRefused, createEgressProxy, hostAllowed, makeChecker,
  openPage, options, requestGuard, upstreamFromEnv,
} from './capture.mjs';
import { launchOptions, loadPlaywright } from './browser.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const PUBLIC = '93.184.216.34';

// A resolver from a table; a list of answers is given out one per call (the last one repeats).
function resolver(table) {
  const calls = {};
  const resolve = async (host) => {
    calls[host] = (calls[host] || 0) + 1;
    const answer = table[host];
    if (answer === undefined) throw Object.assign(new Error('not found'), { code: 'ENOTFOUND' });
    return Array.isArray(answer[0]) ? answer[Math.min(calls[host], answer.length) - 1] : answer;
  };
  return { resolve, calls };
}

// A local HTTP server standing in for the internet, and a connect() that sends every connection to it.
async function fakeInternet() {
  const seen = [];
  const server = http.createServer((req, res) => {
    seen.push({ host: req.headers.host, url: req.url });
    if (req.headers.host === 'redir.example') { res.writeHead(302, { location: 'http://169.254.169.254/latest/meta-data/' }); res.end(); return; }
    res.writeHead(200, { 'content-type': 'text/html' });
    res.end(page(req.headers.host));
  });
  server.on('connect', (req, socket) => { seen.push({ connect: req.url }); socket.end('HTTP/1.1 200 OK\r\n\r\n'); });
  await new Promise((done) => server.listen(0, '127.0.0.1', done));
  const port = server.address().port;
  const asked = [];
  const connect = ({ host, port: wanted }) => { asked.push(`${host}:${wanted}`); return net.connect({ host: '127.0.0.1', port }); };
  return { server, port, seen, asked, connect, close: () => new Promise((done) => { server.closeAllConnections?.(); server.close(done); }) };
}

let pagePort = 0;
function page(host) {
  return `<!doctype html><title>${host}</title><h1>fixture</h1>
<img src="http://127.0.0.1:${pagePort}/loopback.png"><img src="http://rebind.example/x.png"><img src="http://redir.example/r.png">
<img src="http://2130706433/decimal.png"><img src="http://[::ffff:7f00:1]/mapped.png">`;
}

// One request through the proxy: CONNECT or an absolute-form GET. Resolves to the status line.
function through(port, line) {
  return new Promise((done, fail) => {
    const socket = net.connect({ host: '127.0.0.1', port }, () => socket.write(`${line} HTTP/1.1\r\nHost: x\r\n\r\n`));
    let got = '';
    socket.on('data', (chunk) => {
      got += chunk;
      if (got.includes('\r\n')) { socket.destroy(); done(got.split('\r\n')[0]); }
    });
    socket.on('error', fail);
    socket.on('end', () => done(got.split('\r\n')[0]));
  });
}

// ---- addresses ---------------------------------------------------------------------------------------------------

test('literal addresses in every spelling the URL parser accepts are refused', () => {
  for (const url of [
    'http://2130706433/', 'http://0177.0.0.1/', 'http://0x7f.0.0.1/', 'http://0x7f000001/', 'http://127.1/',
    'http://[::ffff:127.0.0.1]/', 'http://[::ffff:7f00:1]/', 'http://[::ffff:a9fe:a9fe]/', 'http://[::1]/', 'http://[::]/',
    'http://169.254.169.254/', 'http://0.0.0.0/', 'http://10.1.2.3/', 'http://100.64.0.1/', 'http://192.168.0.1./',
    'http://localhost./', 'http://LOCALHOST../', 'http://printer.local./', 'http://intranet/', 'http://svc.internal/',
    'http://[fe80::1]/', 'http://[fc00::1]/', 'http://[fd12::1]/', 'http://[ff02::1]/',
    'http://[2002:7f00:1::1]/', 'http://[2002:a9fe:a9fe::]/', 'http://[2001::1]/', 'http://[2001:0:4136:e378::1]/',
    'http://[fec0::1]/', 'http://[100::1]/', 'http://[64:ff9b::7f00:1]/', 'http://[2001:db8::1]/', 'http://[3fff::1]/',
    'http://user:pw@example.com/', 'file:///etc/passwd', 'ftp://example.com/', 'javascript:alert(1)',
  ]) {
    assert.notEqual(hostAllowed(url), '', url);
  }
});

test('public addresses and names pass the shape check', () => {
  for (const url of ['https://example.com/', `http://${PUBLIC}/`, 'http://[2606:4700:4700::1111]/', 'https://EXAMPLE.com./a?b#c',
                     'http://[::ffff:93.184.216.34]/']) {
    assert.equal(hostAllowed(url), '', url);
  }
  assert.equal(addressPublic('2001:4860:4860::8888'), true);
  assert.equal(addressPublic('2001:1ff::1'), false);
});

test('a name is resolved once: an answer that flips to loopback after the first lookup is never used', async () => {
  const { resolve, calls } = resolver({ 'flip.example': [[PUBLIC], ['127.0.0.1']] });
  const check = makeChecker({ resolve });
  assert.deepEqual(await check('flip.example'), { ip: PUBLIC });
  assert.deepEqual(await check('FLIP.example.'), { ip: PUBLIC });
  assert.equal(await addressRefused('https://flip.example/next', check), '');
  assert.equal(calls['flip.example'], 1);
});

test('a name with any non-public answer is refused; a name that does not resolve is not found unless proxied', async () => {
  const { resolve } = resolver({ 'mixed.example': [PUBLIC, '10.0.0.7'], 'v6.example': ['::ffff:169.254.169.254'] });
  const check = makeChecker({ resolve });
  assert.match((await check('mixed.example')).refused, /non-public address \(10\.0\.0\.7\)/);
  assert.match((await check('v6.example')).refused, /non-public/);
  assert.match(await addressRefused('http://nowhere.example/', check), /^NOTFOUND/);
  assert.deepEqual(await makeChecker({ resolve, proxied: true })('nowhere.example'), { name: 'nowhere.example' });
});

test('the upstream proxy is read from HTTPS_PROXY or HTTP_PROXY only', () => {
  assert.deepEqual(upstreamFromEnv({ HTTPS_PROXY: 'http://u:p%40ss@127.0.0.1:3128' }),
                   { host: '127.0.0.1', port: 3128, auth: Buffer.from('u:p@ss').toString('base64') });
  assert.deepEqual(upstreamFromEnv({ http_proxy: 'proxy.example:8080' }), { host: 'proxy.example', port: 8080, auth: '' });
  assert.equal(upstreamFromEnv({ ALL_PROXY: 'socks5://127.0.0.1:1080' }), null);
  assert.equal(upstreamFromEnv({}), null);
});

// ---- the egress proxy --------------------------------------------------------------------------------------------

test('the proxy connects to the address it checked, and refuses non-public targets in any spelling', async (t) => {
  const net0 = await fakeInternet();
  const { resolve, calls } = resolver({ 'public.example': [[PUBLIC], ['127.0.0.1']], 'evil.example': ['127.0.0.1'] });
  const refusals = [];
  const proxy = createEgressProxy({ check: makeChecker({ resolve }), connect: net0.connect, onBlocked: (u) => refusals.push(u) });
  const port = await proxy.listen();
  t.after(async () => { await proxy.close(); await net0.close(); });

  assert.match(await through(port, 'CONNECT public.example:443'), / 200 /);
  assert.match(await through(port, 'CONNECT public.example:443'), / 200 /);       // the second lookup would say 127.0.0.1
  assert.deepEqual(net0.asked, [`${PUBLIC}:443`, `${PUBLIC}:443`]);
  assert.equal(calls['public.example'], 1);
  for (const target of ['evil.example:443', '127.0.0.1:80', '2130706433:80', '0x7f.1:80', '[::ffff:7f00:1]:80', '[::1]:443',
                        'localhost.:80', '[2002:7f00:1::1]:443', '[fec0::1]:443', '[100::1]:80', '[2001::1]:443', '169.254.169.254:80']) {
    assert.match(await through(port, `CONNECT ${target}`), / 403 /, target);
  }
  assert.match(await through(port, 'GET http://evil.example/admin'), / 403 /);
  assert.match(await through(port, 'GET http://10.0.0.1/'), / 403 /);
  assert.equal(net0.asked.length, 2);
  assert.ok(refusals.length >= 14);
});

test('a plain http request is forwarded to the checked address with its own Host header', async (t) => {
  const net0 = await fakeInternet();
  const { resolve } = resolver({ 'public.example': [PUBLIC] });
  const proxy = createEgressProxy({ check: makeChecker({ resolve }), connect: net0.connect });
  const port = await proxy.listen();
  t.after(async () => { await proxy.close(); await net0.close(); });
  const body = await new Promise((done, fail) => {
    http.get({ host: '127.0.0.1', port, path: 'http://public.example/page?q=1', headers: { host: 'public.example' } }, (res) => {
      let text = '';
      res.on('data', (c) => { text += c; });
      res.on('end', () => done({ status: res.statusCode, text }));
    }).on('error', fail);
  });
  assert.equal(body.status, 200);
  assert.match(body.text, /<title>public\.example<\/title>/);
  assert.deepEqual(net0.asked, [`${PUBLIC}:80`]);
  assert.deepEqual(net0.seen.at(-1), { host: 'public.example', url: '/page?q=1' });
});

test('with an upstream proxy every connection is a CONNECT tunnel by host name, after the local check', async (t) => {
  const upstream = await fakeInternet();
  const { resolve } = resolver({ 'public.example': [PUBLIC], 'inside.example': ['10.1.2.3'] });
  const proxy = createEgressProxy({ check: makeChecker({ resolve, proxied: true }),
                                   upstream: { host: '127.0.0.1', port: upstream.port, auth: 'dTpw' } });
  const port = await proxy.listen();
  t.after(async () => { await proxy.close(); await upstream.close(); });
  assert.match(await through(port, 'CONNECT public.example:443'), / 200 /);
  assert.match(await through(port, 'CONNECT unresolved.example:443'), / 200 /);      // the upstream proxy decides
  assert.match(await through(port, `CONNECT ${PUBLIC}:443`), / 200 /);               // a literal stays a literal
  assert.match(await through(port, 'CONNECT inside.example:443'), / 403 /);          // still refused locally
  assert.match(await through(port, 'CONNECT 10.0.0.1:443'), / 403 /);
  assert.deepEqual(upstream.seen.map((s) => s.connect),
                   ['public.example:443', 'unresolved.example:443', `${PUBLIC}:443`]);
});

// ---- the page's own load -------------------------------------------------------------------------------------------

function fakeRoute(url, { main = true, navigation = true, status = 200, location = '', method = 'GET', failures = [] } = {}) {
  const calls = [];
  const response = { status: () => status, headers: () => (location ? { location } : {}), dispose: async () => null };
  const errors = [...failures];
  return {
    calls,
    request: () => ({ url: () => url, method: () => method, isNavigationRequest: () => navigation,
                      frame: () => ({ parentFrame: () => (main ? null : {}) }) }),
    continue: async () => calls.push(['continue']),
    abort: async (why) => calls.push(['abort', why]),
    fulfill: async () => calls.push(['fulfill']),
    fetch: async (opts) => {
      calls.push(['fetch', opts.maxRedirects]);
      if (errors.length) throw new Error(errors.shift());
      return response;
    },
  };
}

test('a page load cut off after its answer is asked again: GET up to 3 tries, other methods and errors once', async () => {
  const { resolve } = resolver({ 'public.example': [PUBLIC] });
  const check = makeChecker({ resolve });
  const run = async (route) => {
    const state = { next: '', refused: '', notOpened: '' };
    await requestGuard({ check, timeout: 5000, state, blocked: () => null })(route);
    return state;
  };
  const twice = fakeRoute('https://public.example/', { failures: ['route.fetch: aborted'] });
  await run(twice);
  assert.deepEqual(twice.calls, [['fetch', 0], ['fetch', 0], ['fulfill']]);
  const always = fakeRoute('https://public.example/', { failures: ['route.fetch: aborted', 'read ECONNRESET', 'socket hang up'] });
  assert.equal((await run(always)).notOpened, 'socket hang up');
  assert.deepEqual(always.calls, [['fetch', 0], ['fetch', 0], ['fetch', 0], ['abort', 'failed']]);
  const post = fakeRoute('https://public.example/', { method: 'POST', failures: ['route.fetch: aborted'] });
  await run(post);
  assert.deepEqual(post.calls, [['fetch', 0], ['abort', 'failed']]);
  const timeout = fakeRoute('https://public.example/', { failures: ['route.fetch: Timeout 5000ms exceeded'] });
  await run(timeout);
  assert.deepEqual(timeout.calls, [['fetch', 0], ['abort', 'failed']]);
});

test('a redirect of the page\'s own load to a private address is refused before it is asked for', async () => {
  const { resolve } = resolver({ 'public.example': [PUBLIC], 'rebind.example': ['10.0.0.9'] });
  const check = makeChecker({ resolve });
  for (const location of ['http://169.254.169.254/latest/meta-data/', 'http://rebind.example/', 'http://2130706433/', '//[::1]/x']) {
    const state = { next: '', refused: '', notOpened: '' };
    const blocked = [];
    const route = fakeRoute('https://public.example/', { status: 302, location });
    await requestGuard({ check, timeout: 5000, state, blocked: (u) => blocked.push(u) })(route);
    assert.match(state.refused, /^redirected to /, location);
    assert.deepEqual(route.calls, [['fetch', 0], ['abort', 'blockedbyclient']]);
    assert.equal(blocked.length, 1);
  }
});

test('an allowed redirect is stepped, a frame redirect is blocked, a sub-request to a private name is aborted', async () => {
  const { resolve } = resolver({ 'public.example': [PUBLIC], 'next.example': [PUBLIC], 'evil.example': ['192.168.1.1'] });
  const check = makeChecker({ resolve });
  let state = { next: '', refused: '', notOpened: '' };
  await requestGuard({ check, timeout: 5000, state, blocked: () => null })(fakeRoute('https://public.example/', { status: 301, location: '/b' }));
  assert.equal(state.next, 'https://public.example/b');
  state = { next: '', refused: '', notOpened: '' };
  const frame = fakeRoute('https://public.example/f', { main: false, status: 302, location: 'https://next.example/' });
  await requestGuard({ check, timeout: 5000, state, blocked: () => null })(frame);
  assert.deepEqual(frame.calls.at(-1), ['abort', 'blockedbyclient']);
  assert.equal(state.next, '');
  const image = fakeRoute('https://evil.example/i.png', { navigation: false });
  await requestGuard({ check, timeout: 5000, state, blocked: () => null })(image);
  assert.deepEqual(image.calls, [['abort', 'blockedbyclient']]);
});

test('openPage follows at most MAX_REDIRECTS steps', async () => {
  const state = {};
  const page = { goto: async () => { state.next = 'https://public.example/again'; return null; } };
  await assert.rejects(openPage(page, 'https://public.example/', state, 5000), new RegExp(`more than ${MAX_REDIRECTS} redirects`));
});

// ---- arguments ---------------------------------------------------------------------------------------------------

test('flags that would route around the egress proxy are refused', () => {
  for (const flag of ['--proxy-server=direct://', '--no-proxy-server', '--host-resolver-rules=MAP * 127.0.0.1', '--proxy-bypass-list=*',
                      '--disable-web-security', '--force-webrtc-ip-handling-policy=default', '--remote-debugging-port=9222']) {
    assert.ok(UNSAFE_FLAG.test(flag), flag);
    assert.throws(() => options(['--url', 'https://example.com/', '--out', '/x', '--browser-arg', flag]), Refused);
  }
  for (const flag of ['--renderer-cmd-prefix=sh -c x', '--utility-cmd-prefix=x', '--gpu-launcher=x', '--browser-subprocess-path=/x',
                      '--plugin-launcher=x', '--ppapi-plugin-launcher=x', '--zygote-cmd-prefix=x']) {
    assert.ok(UNSAFE_FLAG.test(flag), flag);
    assert.throws(() => options(['--url', 'https://example.com/', '--out', '/x', '--browser-arg', flag]), Refused);
  }
  const opt = options(['--url', 'https://example.com/', '--out', '/x', '--browser-arg', '--single-process', '--browser-arg', '--no-sandbox',
                       '--locale', 'ko-KR']);
  assert.deepEqual(opt.browserArgs, ['--single-process', '--no-sandbox']);
  assert.equal(opt.locale, 'ko-KR');
  assert.throws(() => options(['--url', 'https://example.com/', '--out', '/x', '--locale', 'ko KR']), Refused);
});

test('the default launch is sandboxed and multi-process', () => {
  const plain = launchOptions({ browserArgs: [], extra: [] });
  assert.equal(plain.chromiumSandbox, true);
  assert.ok(!plain.args.includes('--single-process') && !plain.args.includes('--no-sandbox'));
  assert.equal(plain.executablePath, undefined);
  assert.equal(launchOptions({ browserArgs: ['--no-sandbox'] }).chromiumSandbox, false);
});

test('require-proxy: without HTTPS_PROXY or HTTP_PROXY the capture refuses to run', () => {
  const env = Object.fromEntries(Object.entries(process.env).filter(([k]) => !/^(https?|all)_proxy$/i.test(k)));
  const run = spawnSync(process.execPath, [path.join(HERE, 'capture.mjs'), '--url', 'https://example.com/', '--out', path.join(HERE, 'never'),
                                           '--require-proxy', 'true'], { env, encoding: 'utf8' });
  assert.equal(run.status, 2);
  assert.match(run.stderr, /refused: no proxy/);
});

// ---- the browser, through the proxy ------------------------------------------------------------------------------

test('Chrome sends every request through the egress proxy, loopback included', { skip: !process.env.WF_TEST_PLAYWRIGHT }, async (t) => {
  const net0 = await fakeInternet();
  pagePort = net0.port;
  const { resolve } = resolver({ 'site.example': [PUBLIC], 'rebind.example': [[PUBLIC], ['10.0.0.1']], 'redir.example': [PUBLIC] });
  const check = makeChecker({ resolve });
  await check('rebind.example');          // the first answer is public; the second (never asked) would be private
  const refused = [];
  const proxy = createEgressProxy({ check, connect: net0.connect, onBlocked: (u, why) => refused.push(`${u} ${why}`) });
  const port = await proxy.listen();
  const { chromium } = loadPlaywright(process.env.WF_TEST_PLAYWRIGHT);
  const browserArgs = (process.env.WF_TEST_BROWSER_ARGS || '').split(' ').filter(Boolean);
  const browser = await chromium.launch(launchOptions({
    chrome: process.env.WF_TEST_CHROME, browserArgs, proxy: { server: `http://127.0.0.1:${port}`, bypass: '<-loopback>' },
    extra: ['--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1', '--force-webrtc-ip-handling-policy=disable_non_proxied_udp'] }));
  t.after(async () => { await browser.close(); await proxy.close(); await net0.close(); });
  const context = await browser.newContext();
  const pageNow = await context.newPage();
  const response = await pageNow.goto('http://site.example/', { waitUntil: 'load', timeout: 15000 });
  assert.equal(response.status(), 200);
  assert.equal(await pageNow.title(), 'site.example');
  await pageNow.waitForTimeout(500);
  const paths = net0.seen.map((s) => s.url);
  assert.ok(!paths.includes('/loopback.png'), 'a loopback image went around the proxy');
  assert.ok(!paths.includes('/decimal.png') && !paths.includes('/mapped.png'));
  assert.ok(!net0.seen.some((s) => s.url === '/latest/meta-data/'), 'a redirect to the metadata address was followed');
  assert.ok(refused.some((line) => line.includes('127.0.0.1')));
  assert.ok(refused.some((line) => line.includes('169.254.169.254')));
  assert.ok(net0.asked.every((a) => a.startsWith(`${PUBLIC}:`)), net0.asked.join(' '));
});

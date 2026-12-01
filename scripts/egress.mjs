// The address rules of capture.mjs and the egress proxy that enforces them for every connection the browser makes.
//
// Rules: http and https only, no user name or password in the address; localhost, single-label and local-only names
// (trailing dots dropped, any case) are refused; so are loopback, private, link-local, shared, documentation,
// benchmarking, multicast and other non-public addresses, as literals in any spelling the URL parser accepts
// (decimal, octal, hex IPv4; IPv4-mapped IPv6) and as what a name resolves to. IPv6 is public only inside 2000::/3,
// without 2001::/23 (Teredo, benchmarking, ORCHID), 2001:db8::/32, 2002::/16 (6to4) and 3fff::/20.
//
// The proxy resolves each host name once per run and refuses a name whose answer is not public. Without an upstream
// proxy it connects to the address it checked, so a name whose answer changes after the first lookup (DNS rebinding)
// cannot reach a second address. With an upstream proxy (HTTPS_PROXY or HTTP_PROXY) every connection goes through it
// as a CONNECT tunnel to the host NAME after the same local check: the upstream proxy resolves the name itself and its
// allow list is the guard there (a name that cannot be resolved here is handed over the same way).
import dns from 'node:dns';
import http from 'node:http';
import net from 'node:net';

const LOCAL_NAMES = /(^|\.)(localhost|local|localdomain|internal|intranet|corp|lan|home|home\.arpa|test|invalid|onion)$/i;

export function ipv4Public(ip) {
  const [a, b, c] = ip.split('.').map(Number);
  if (a === 0 || a === 10 || a === 127 || a >= 224) return false;            // this network, private, loopback, multicast, reserved
  if (a === 100 && b >= 64 && b <= 127) return false;                         // shared address space
  if (a === 169 && b === 254) return false;                                   // link-local
  if (a === 172 && b >= 16 && b <= 31) return false;                          // private
  if (a === 192 && b === 168) return false;                                   // private
  if (a === 192 && b === 0 && (c === 0 || c === 2)) return false;             // protocol assignments, documentation
  if (a === 192 && b === 88 && c === 99) return false;                        // 6to4 relay anycast
  if (a === 198 && (b === 18 || b === 19)) return false;                      // benchmarking
  if (a === 198 && b === 51 && c === 100) return false;                       // documentation
  if (a === 203 && b === 0 && c === 113) return false;                        // documentation
  return true;
}

// The eight 16-bit groups of an IPv6 address, or null.
export function ipv6Groups(ip) {
  let text = String(ip).toLowerCase().replace(/^\[|\]$/g, '').replace(/%.*$/, '');
  if (net.isIPv6(text) !== true) return null;
  const tail = text.match(/(\d+)\.(\d+)\.(\d+)\.(\d+)$/);
  if (tail) {
    const [a, b, c, d] = tail.slice(1).map(Number);
    text = text.slice(0, tail.index) + ((a << 8) | b).toString(16) + ':' + ((c << 8) | d).toString(16);
  }
  const [head, rest] = text.includes('::') ? text.split('::') : [text, null];
  const left = head ? head.split(':') : [];
  const right = rest ? rest.split(':') : [];
  const fill = rest === null ? [] : new Array(8 - left.length - right.length).fill('0');
  const groups = [...left, ...fill, ...right].map((g) => parseInt(g, 16));
  return groups.length === 8 && groups.every((g) => g >= 0 && g <= 0xffff) ? groups : null;
}

export function ipv6Public(ip) {
  const g = ipv6Groups(ip);
  if (!g) return false;
  if (g.slice(0, 5).every((x) => x === 0) && g[5] === 0xffff) {              // ::ffff:0:0/96, IPv4-mapped
    return ipv4Public(`${g[6] >> 8}.${g[6] & 255}.${g[7] >> 8}.${g[7] & 255}`);
  }
  if ((g[0] & 0xe000) !== 0x2000) return false;                              // only 2000::/3 is global unicast
  if (g[0] === 0x2001 && g[1] < 0x0200) return false;                         // 2001::/23: Teredo, benchmarking, ORCHID
  if (g[0] === 0x2001 && g[1] === 0x0db8) return false;                       // documentation
  if (g[0] === 0x2002) return false;                                          // 6to4: carries an IPv4 address of any kind
  if (g[0] === 0x3fff && g[1] < 0x1000) return false;                         // documentation (3fff::/20)
  return true;
}

export function addressPublic(ip) {
  const kind = net.isIP(String(ip).replace(/^\[|\]$/g, ''));
  return kind === 4 ? ipv4Public(ip) : kind === 6 ? ipv6Public(ip) : false;
}

// A host name as the checks see it: no brackets, no trailing dots (`localhost.` is `localhost`), lower case.
export function bareHost(hostname) {
  return String(hostname).replace(/^\[|\]$/g, '').replace(/\.+$/, '').toLowerCase();
}

// The checks that need no lookup, on a host the URL parser has already normalised: '' or why not.
export function hostShape(host) {
  if (!host) return 'the address has no host';
  if (net.isIP(host)) return addressPublic(host) ? '' : `${host} is not a public address`;
  if (!host.includes('.')) return `${host} is a local name`;
  if (LOCAL_NAMES.test(host)) return `${host} is a local or internal name`;
  return '';
}

// The checks that need no lookup: scheme, credentials, the shape of the host name.
export function hostAllowed(raw) {
  let u;
  try { u = new URL(raw); } catch { return 'not a web address'; }
  if (u.protocol !== 'http:' && u.protocol !== 'https:') return `${u.protocol} addresses are not opened (http and https only)`;
  if (u.username || u.password) return 'an address with a user name or password is not opened';
  return hostShape(bareHost(u.hostname));
}

async function systemResolve(host) {
  return (await dns.promises.lookup(host, { all: true, verbatim: true })).map((found) => found.address);
}

// One lookup per host for the whole run. resolve(host) gives the addresses; the answer is kept, so a later lookup
// that would give another address is never made. The result: { ip } to connect to, { refused } or { notFound }; with
// `proxied` a name that does not resolve here gives { name } (the upstream proxy resolves it).
export function makeChecker({ resolve = systemResolve, proxied = false } = {}) {
  const answers = new Map();
  return function check(hostname) {
    const host = bareHost(hostname);
    const shape = hostShape(host);
    if (shape) return Promise.resolve({ refused: shape });
    if (net.isIP(host)) return Promise.resolve({ ip: host });
    if (!answers.has(host)) {
      answers.set(host, Promise.resolve().then(() => resolve(host)).then(
        (found) => {
          if (!found || !found.length) return proxied ? { name: host } : { notFound: `${host}: no address` };
          const bad = found.filter((a) => !addressPublic(a));
          return bad.length ? { refused: `${host} resolves to a non-public address (${bad[0]})` } : { ip: found[0] };
        },
        (error) => (proxied ? { name: host } : { notFound: `${host}: ${error.code || error.message}` })));
    }
    return answers.get(host);
  };
}

// '' when the address may be asked for, else why not ('NOTFOUND …' when the name did not resolve).
export async function addressRefused(raw, check) {
  const shape = hostAllowed(raw);
  if (shape) return shape;
  const answer = await check(new URL(raw).hostname);
  return answer.refused || (answer.notFound ? `NOTFOUND ${answer.notFound}` : '');
}

// The upstream proxy named in the environment: { host, port, auth } or null. ALL_PROXY is not used: a SOCKS proxy
// cannot carry the CONNECT tunnels below.
export function upstreamFromEnv(env = process.env) {
  const raw = ['HTTPS_PROXY', 'https_proxy', 'HTTP_PROXY', 'http_proxy'].map((k) => env[k]).find(Boolean);
  if (!raw) return null;
  let u;
  try { u = new URL(raw.includes('://') ? raw : `http://${raw}`); } catch { return null; }
  if (u.protocol !== 'http:') return null;
  const auth = u.username ? Buffer.from(`${decodeURIComponent(u.username)}:${decodeURIComponent(u.password)}`).toString('base64') : '';
  return { host: bareHost(u.hostname), port: Number(u.port) || 80, auth };
}

function hostPort(authority, fallback) {
  const u = new URL(`http://${authority}`);
  return { host: bareHost(u.hostname), port: Number(u.port) || fallback };
}

function formatTarget(address, port) {
  return `${net.isIPv6(address) ? `[${address}]` : address}:${port}`;
}

// A socket to `address:port`, straight or through a CONNECT tunnel of the upstream proxy (`address` is then a name).
function open(address, port, { upstream, connect }) {
  return new Promise((done, fail) => {
    if (!upstream) {
      const socket = connect({ host: address, port });
      socket.once('connect', () => { socket.removeListener('error', fail); done(socket); });
      socket.once('error', fail);
      return;
    }
    const socket = connect({ host: upstream.host, port: upstream.port });
    let seen = Buffer.alloc(0);
    const onData = (chunk) => {
      seen = Buffer.concat([seen, chunk]);
      const end = seen.indexOf('\r\n\r\n');
      if (end < 0) return;
      socket.removeListener('data', onData);
      socket.removeListener('error', fail);
      const status = Number(seen.toString('latin1', 0, end).split(' ')[1]);
      if (status !== 200) { socket.destroy(); fail(new Error(`upstream proxy answered ${status} for ${formatTarget(address, port)}`)); return; }
      if (seen.length > end + 4) socket.unshift(seen.subarray(end + 4));
      done(socket);
    };
    socket.once('error', fail);
    socket.once('connect', () => {
      const target = formatTarget(address, port);
      socket.write(`CONNECT ${target} HTTP/1.1\r\nHost: ${target}\r\n`
                   + (upstream.auth ? `Proxy-Authorization: Basic ${upstream.auth}\r\n` : '') + '\r\n');
    });
    socket.on('data', onData);
  });
}

const HOP = new Set(['connection', 'keep-alive', 'proxy-connection', 'proxy-authorization', 'proxy-authenticate', 'te', 'trailer',
                     'transfer-encoding', 'upgrade']);

// The proxy server. `check` is a makeChecker() function shared with the request guard, so both act on one answer.
// `onBlocked(target, why)` hears every refusal. Returns { server, listen(): Promise<port>, close() }.
export function createEgressProxy({ check, upstream = null, connect = net.connect, onBlocked = () => {} }) {
  async function decide(host, port) {
    if (!Number.isInteger(port) || port < 1 || port > 65535) return { refused: `port ${port} is not opened` };
    const answer = await check(host);
    if (answer.refused || answer.notFound) return { refused: answer.refused || `not found: ${answer.notFound}` };
    // Through an upstream proxy the tunnel names the host (its allow list matches names); straight, the checked address.
    return { address: upstream ? host : (answer.ip || answer.name) };
  }

  const server = http.createServer(async (req, res) => {
    let target;
    try { target = new URL(req.url); } catch { res.writeHead(400).end(); return; }
    if (target.protocol !== 'http:' || target.username || target.password) {
      onBlocked(req.url, 'not a plain http request'); res.writeHead(403).end(); return;
    }
    const { host, port } = hostPort(target.host, 80);
    const decision = await decide(host, port);
    if (decision.refused) { onBlocked(req.url, decision.refused); res.writeHead(403, { 'content-type': 'text/plain' }).end('refused'); return; }
    let socket;
    try { socket = await open(decision.address, port, { upstream, connect }); } catch (error) {
      onBlocked(req.url, String(error.message || error)); res.writeHead(502).end(); return;
    }
    const headers = Object.fromEntries(Object.entries(req.headers).filter(([k]) => !HOP.has(k)));
    headers.connection = 'close';
    // No `agent` option: with agent:false Node ignores createConnection and dials host:port itself. host and port
    // name the checked address (or the upstream proxy) all the same, so even then nothing else could be reached.
    const out = http.request({ createConnection: () => socket, host: upstream ? upstream.host : decision.address,
                               port: upstream ? upstream.port : port, method: req.method, path: target.pathname + target.search,
                               headers, setHost: false });
    out.on('response', (answer) => {
      const back = Object.fromEntries(Object.entries(answer.headers).filter(([k]) => !HOP.has(k)));
      res.writeHead(answer.statusCode, back);
      answer.pipe(res);
    });
    out.on('error', () => { if (!res.headersSent) res.writeHead(502); res.end(); });
    req.pipe(out);
  });

  server.on('connect', async (req, client, head) => {
    client.on('error', () => null);
    let host;
    let port;
    try { ({ host, port } = hostPort(req.url, 443)); } catch {
      client.end('HTTP/1.1 400 Bad Request\r\n\r\n'); return;
    }
    const decision = await decide(host, port);
    if (decision.refused) {
      onBlocked(req.url, decision.refused);
      client.end('HTTP/1.1 403 Forbidden\r\n\r\n');
      return;
    }
    let socket;
    try { socket = await open(decision.address, port, { upstream, connect }); } catch (error) {
      onBlocked(req.url, String(error.message || error));
      client.end('HTTP/1.1 502 Bad Gateway\r\n\r\n');
      return;
    }
    socket.on('error', () => client.destroy());
    client.write('HTTP/1.1 200 Connection Established\r\n\r\n');
    if (head && head.length) socket.write(head);
    socket.pipe(client);
    client.pipe(socket);
  });
  server.on('clientError', (error, socket) => socket.destroy());

  const sockets = new Set();
  server.on('connection', (socket) => { sockets.add(socket); socket.on('close', () => sockets.delete(socket)); });
  return {
    server,
    listen: () => new Promise((done, fail) => {
      server.once('error', fail);
      server.listen(0, '127.0.0.1', () => done(server.address().port));
    }),
    close: () => new Promise((done) => { for (const s of sockets) s.destroy(); server.close(() => done()); }),
  };
}

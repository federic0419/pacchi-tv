const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const qrcode = require('qrcode-generator');

const PORT = process.env.PORT || 3000;
// Dopo quanti minuti senza collegamento un posto (TV o telecomando) si libera da solo.
const IDLE = Number(process.env.IDLE_MINUTES || 20) * 60000;
const page = fs.readFileSync(path.join(__dirname, 'public', 'index.html'));
const bgPath = path.join(__dirname, 'public', 'bg.jpg');
const bg = fs.existsSync(bgPath) ? fs.readFileSync(bgPath) : null;

// Suoni già pronti in public/sounds, serviti alla TV.
const SKEYS = ['roll', 'lo', 'hi', 'top', 'ring', 'no', 'yes', 'swap', 'final', 'bg'];
const soundFiles = {};
for (const k of SKEYS) {
  const f = path.join(__dirname, 'public', 'sounds', k + '.mp3');
  if (fs.existsSync(f)) soundFiles[k] = fs.readFileSync(f);
}
const settings = { music: true };
function soundsMsg() {
  return 'event: sounds\ndata: ' + JSON.stringify({ music: settings.music }) + '\n\n';
}
function broadcastSounds() {
  const m = soundsMsg();
  for (const x of clients) { try { x.res.write(m); } catch (e) {} }
}

const ROLES = ['tv', 'remote'];
let state = null;
const slots = { tv: null, remote: null }; // { token, lastSeen }
const clients = new Set(); // { res, role, token }

const now = () => Date.now();
const holds = (role, token) => !!(slots[role] && token && slots[role].token === token);
const connected = role => { let c = 0; for (const x of clients) if (x.role === role) c++; return c; };

function send(res, code, obj) {
  res.writeHead(code, { 'content-type': 'application/json', 'cache-control': 'no-store' });
  res.end(obj === undefined ? '' : JSON.stringify(obj));
}
function readBody(req, cb) {
  let b = '';
  req.on('data', c => { b += c; if (b.length > 60000) req.destroy(); });
  req.on('end', () => { try { cb(JSON.parse(b || '{}')); } catch (e) { cb(null); } });
}
function kick(role) {
  for (const x of [...clients]) {
    if (x.role !== role) continue;
    try { x.res.write('event: kicked\ndata: 1\n\n'); x.res.end(); } catch (e) {}
    clients.delete(x);
  }
}
// Abbinamento con QR code: la TV chiede un codice monouso, il telefono lo usa per diventare il telecomando.
const PAIR_TTL = 10 * 60000;
let pairing = null; // { code, exp }
function newCode() {
  const A = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  let c = '';
  for (let i = 0; i < 6; i++) c += A[crypto.randomInt(A.length)];
  return c;
}
function pairMsg() {
  return 'event: pair\ndata: ' + JSON.stringify({ paired: !!slots.remote }) + '\n\n';
}
function broadcastPair() {
  const m = pairMsg();
  for (const x of clients) if (x.role === 'tv') { try { x.res.write(m); } catch (e) {} }
}

function broadcast() {
  const msg = 'data: ' + JSON.stringify(state) + '\n\n';
  for (const x of clients) { try { x.res.write(msg); } catch (e) {} }
}
function validState(d) {
  return d && d.v === 1 && Array.isArray(d.opened) && Array.isArray(d.offers) && d.opened.length <= 20 && d.offers.length <= 40;
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost');
  const p = url.pathname;

  if (req.method === 'GET' && (p === '/' || p === '/index.html')) {
    res.writeHead(200, { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-cache' });
    return res.end(page);
  }

  // Un dispositivo chiede il posto di TV o di telecomando.
  if (req.method === 'POST' && p === '/claim') {
    return readBody(req, b => {
      if (!b || !ROLES.includes(b.role)) return send(res, 400);
      const role = b.role, s = slots[role];
      if (holds(role, b.token)) { s.lastSeen = now(); return send(res, 200, { token: b.token }); }
      if (role === 'remote') {
        // Il telecomando entra solo con il codice del QR mostrato sulla TV.
        const code = String(b.pair || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
        if (!pairing || !code || code !== pairing.code || now() > pairing.exp) return send(res, 409, { needPair: true });
        pairing = null;
        const token = crypto.randomBytes(18).toString('hex');
        kick('remote');
        slots.remote = { token, lastSeen: now() };
        broadcastPair();
        return send(res, 200, { token });
      }
      if (s && (connected(role) > 0 || now() - s.lastSeen < IDLE)) return send(res, 409, { busy: true });
      const token = crypto.randomBytes(18).toString('hex');
      kick(role);
      slots[role] = { token, lastSeen: now() };
      send(res, 200, { token });
    });
  }

  // La TV può liberare il telecomando e viceversa (per cambiare dispositivo).
  if (req.method === 'POST' && p === '/release') {
    return readBody(req, b => {
      if (!b || !ROLES.includes(b.role)) return send(res, 400);
      if (!holds('tv', b.token) && !holds('remote', b.token)) return send(res, 403);
      slots[b.role] = null;
      kick(b.role);
      if (b.role === 'remote') broadcastPair();
      send(res, 204);
    });
  }

  if (req.method === 'GET' && p === '/events') {
    const role = url.searchParams.get('role'), token = url.searchParams.get('token');
    if (!ROLES.includes(role) || !holds(role, token)) return send(res, 403);
    res.writeHead(200, { 'content-type': 'text/event-stream', 'cache-control': 'no-cache', connection: 'keep-alive', 'x-accel-buffering': 'no' });
    res.write('retry: 2000\n\n');
    res.write('data: ' + JSON.stringify(state) + '\n\n');
    res.write(soundsMsg());
    if (role === 'tv') res.write(pairMsg());
    const c = { res, role, token };
    clients.add(c);
    slots[role].lastSeen = now();
    const ping = setInterval(() => {
      try { res.write(': ping\n\n'); } catch (e) {}
      if (holds(role, token)) slots[role].lastSeen = now();
    }, 25000);
    req.on('close', () => {
      clearInterval(ping);
      clients.delete(c);
      if (holds(role, token)) slots[role].lastSeen = now();
    });
    return;
  }

  if (req.method === 'GET' && p === '/bg.jpg' && bg) {
    res.writeHead(200, { 'content-type': 'image/jpeg', 'cache-control': 'public, max-age=86400' });
    return res.end(bg);
  }

  const sm = p.match(/^\/sounds\/([a-z]+)\.mp3$/);
  if (req.method === 'GET' && sm && soundFiles[sm[1]]) {
    res.writeHead(200, { 'content-type': 'audio/mpeg', 'cache-control': 'public, max-age=86400' });
    return res.end(soundFiles[sm[1]]);
  }

  // Comandi dal telecomando: prova un suono sulla TV, musica di sottofondo sì/no.
  if (req.method === 'POST' && p === '/cmd') {
    if (!holds('remote', req.headers['x-token'])) return send(res, 403);
    return readBody(req, b => {
      if (!b) return send(res, 400);
      if (b.type === 'music') { settings.music = !!b.on; broadcastSounds(); return send(res, 204); }
      if (b.type === 'test' && SKEYS.includes(b.key)) {
        const m = 'event: cmd\ndata: ' + JSON.stringify({ type: 'test', key: b.key }) + '\n\n';
        for (const x of clients) if (x.role === 'tv') { try { x.res.write(m); } catch (e) {} }
        return send(res, 204);
      }
      send(res, 400);
    });
  }

  // La TV chiede un nuovo codice da mostrare nel QR.
  if (req.method === 'POST' && p === '/pair') {
    return readBody(req, b => {
      if (!b || !holds('tv', b.token)) return send(res, 403);
      if (slots.remote) return send(res, 409, { paired: true });
      pairing = { code: newCode(), exp: now() + PAIR_TTL };
      const proto = String(req.headers['x-forwarded-proto'] || 'http').split(',')[0];
      const base = proto + '://' + req.headers.host + '/';
      const link = base + '?p=' + pairing.code + '#telecomando';
      const q = qrcode(0, 'M');
      q.addData(link);
      q.make();
      send(res, 200, { code: pairing.code, base, svg: q.createSvgTag({ cellSize: 8, margin: 2, scalable: true }), ttl: PAIR_TTL });
    });
  }

  // Solo il telecomando collegato può cambiare la partita.
  if (req.method === 'POST' && p === '/state') {
    const token = req.headers['x-token'];
    if (!holds('remote', token)) return send(res, 403);
    return readBody(req, d => {
      if (!validState(d)) return send(res, 400);
      state = d;
      slots.remote.lastSeen = now();
      broadcast();
      send(res, 204);
    });
  }

  send(res, 404);
});

server.listen(PORT, () => console.log('Pacchi in TV su porta ' + PORT));

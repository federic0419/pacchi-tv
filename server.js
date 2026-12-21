const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const PORT = process.env.PORT || 3000;
// Dopo quanti minuti senza collegamento un posto (TV o telecomando) si libera da solo.
const IDLE = Number(process.env.IDLE_MINUTES || 20) * 60000;
const page = fs.readFileSync(path.join(__dirname, 'public', 'index.html'));
const bgPath = path.join(__dirname, 'public', 'bg.jpg');
const bg = fs.existsSync(bgPath) ? fs.readFileSync(bgPath) : null;

// Suoni caricati dal telecomando (restano in memoria finché il servizio è acceso).
const SKEYS = ['roll', 'lo', 'hi', 'top', 'ring', 'no', 'yes', 'swap', 'final', 'bg'];
const MAX_FILE = 8 * 1024 * 1024, MAX_TOTAL = 80 * 1024 * 1024;
const sounds = {}; // key -> { buf, type, name, ver }
const settings = { music: false };
let sver = 0;
function soundsMsg() {
  const files = {};
  for (const k in sounds) files[k] = { ver: sounds[k].ver, name: sounds[k].name };
  return 'event: sounds\ndata: ' + JSON.stringify({ files, music: settings.music }) + '\n\n';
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

  // Il telecomando carica un file audio per un momento del gioco.
  if (req.method === 'POST' && p === '/sound') {
    const key = url.searchParams.get('key');
    if (!holds('remote', req.headers['x-token'])) return send(res, 403);
    if (!SKEYS.includes(key)) return send(res, 400);
    const chunks = []; let size = 0, big = false;
    req.on('data', c => { size += c.length; if (size > MAX_FILE) big = true; else chunks.push(c); });
    req.on('end', () => {
      if (big) return send(res, 413);
      let total = size;
      for (const k in sounds) if (k !== key) total += sounds[k].buf.length;
      if (total > MAX_TOTAL) return send(res, 413);
      sounds[key] = { buf: Buffer.concat(chunks), type: String(req.headers['content-type'] || 'application/octet-stream').slice(0, 80), name: String(url.searchParams.get('name') || 'audio').slice(0, 120), ver: ++sver };
      broadcastSounds();
      send(res, 204);
    });
    return;
  }
  if (req.method === 'POST' && p === '/sound/remove') {
    if (!holds('remote', req.headers['x-token'])) return send(res, 403);
    delete sounds[url.searchParams.get('key')];
    broadcastSounds();
    return send(res, 204);
  }
  if (req.method === 'GET' && p === '/sound') {
    const role = url.searchParams.get('role'), s = sounds[url.searchParams.get('key')];
    if (!ROLES.includes(role) || !holds(role, url.searchParams.get('token'))) return send(res, 403);
    if (!s) return send(res, 404);
    res.writeHead(200, { 'content-type': s.type, 'cache-control': 'no-store' });
    return res.end(s.buf);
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

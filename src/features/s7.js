// Station 7 — APIs and the backend. Where the request becomes a query, and
// where the server makes its own requests.
//
// Three features, three places where data crosses a boundary:
//
//   1. Product search.  THE MISSING CHECK: the search term is pasted into the
//      SQL string, so the term can end the string and add its own condition.
//   2. Image import.    THE MISSING CHECK: the server fetches whatever URL it
//      is given, including addresses only the server can reach.
//   3. File download.   THE MISSING CHECK: the file name is joined to a folder
//      without asking whether the result is still inside it.
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const { json, text } = require('../http');

// Uploads and downloads live in the server's data directory, the same one the
// database uses, so a test run and a real run never share files.
const DATA_DIR = process.env.DATA_DIR || path.join(__dirname, '..', '..', 'data', 'default');
const FILES_DIR = path.join(DATA_DIR, 'files');

function ensureFiles() {
  fs.mkdirSync(path.join(FILES_DIR, 'public'), { recursive: true });
  const welcome = path.join(FILES_DIR, 'public', 'welcome.txt');
  if (!fs.existsSync(welcome)) fs.writeFileSync(welcome, 'Welcome to NileShop. This file is meant to be public.\n');
  const secret = path.join(FILES_DIR, 'secret.txt');
  if (!fs.existsSync(secret)) fs.writeFileSync(secret, 'INTERNAL: supplier contract, 8000 cents per unit.\n');
}

module.exports = function register(router, { db, lab }) {
  ensureFiles();

  // ---- 1. SQL injection ---------------------------------------------------
  router.get('/api/products/search', (ctx) => {
    const q = String(ctx.query.get('q') || '');
    const mode = lab.mode('s7', ctx.req);

    if (mode === 'naive') {
      // THE FIX THAT FAILS: escape the quote before pasting the term in.
      // It escapes the double quote, and the string is delimited by a single
      // one, so the attack does not even notice the patch.
      const escaped = q.replace(/"/g, '""');
      const sql = `SELECT id, name, price_cents FROM products WHERE name LIKE '%${escaped}%'`;
      try {
        return json(ctx.res, 200, { query: q, sql, rows: db.prepare(sql).all(), build: 'naive' });
      } catch (err) {
        return json(ctx.res, 500, { query: q, sql, error: err.message });
      }
    }

    if (mode === 'fixed') {
      // Fixed: the term is a value, never part of the statement. The database
      // is told where the value goes, so a quote in the value is just a quote.
      const rows = db.prepare('SELECT id, name, price_cents FROM products WHERE name LIKE ?').all(`%${q}%`);
      return json(ctx.res, 200, { query: q, rows, build: 'fixed' });
    }
    // VULNERABLE: string concatenation. Try q = ' OR 1=1 --
    const sql = `SELECT id, name, price_cents FROM products WHERE name LIKE '%${q}%'`;
    try {
      const rows = db.prepare(sql).all();
      json(ctx.res, 200, { query: q, sql, rows, build: 'vuln' });
    } catch (err) {
      json(ctx.res, 500, { query: q, sql, error: err.message });
    }
  });

  // ---- 2. SSRF ------------------------------------------------------------
  // An internal service on the same machine. It trusts callers that come from
  // inside, and it never expects the internet to reach it.
  router.get('/internal/metadata', (ctx) => {
    // Node reports a loopback IPv4 connection as ::ffff:127.0.0.1 on a dual-stack
    // socket, so all three spellings count as "inside".
    const remote = ctx.req.socket.remoteAddress;
    const fromInside = ['127.0.0.1', '::1', '::ffff:127.0.0.1'].includes(remote);
    const trusted = ctx.req.headers['x-internal'] === '1';
    if (!fromInside || !trusted) return text(ctx.res, 403, 'internal only');
    text(ctx.res, 200, 'INTERNAL_TOKEN=lab-secret-9f2\nDB_DSN=postgres://nileshop@db:5432/orders\n');
  });

  // An internal maintenance route: it trusts the socket, checks the internal header, and rotates the
  // key. It takes GET because that is how the internal scheduler calls it, which is also why it is
  // reachable by anything the server itself fetches - the whole point of the SSRF row that asks
  // whether a fetch can change state rather than only read a page. Planted 2026-12-18: until then
  // the SSRF surface could only read /internal/metadata, so the class could not go past a chain.
  const keyState = { value: 'k1', rotatedAt: null };
  router.get('/internal/rotate', (ctx) => {
    const remote = ctx.req.socket.remoteAddress;
    const fromInside = ['127.0.0.1', '::1', '::ffff:127.0.0.1'].includes(remote);
    if (!fromInside || ctx.req.headers['x-internal'] !== '1') return text(ctx.res, 403, 'internal only');
    keyState.value = 'k' + (Number(keyState.value.slice(1)) + 1);
    keyState.rotatedAt = new Date().toISOString();
    text(ctx.res, 200, 'rotated to ' + keyState.value + '\n');
  });
  // The legitimate way to rotate: an admin, from the panel. It is the control for the row above,
  // so a build that simply cannot rotate cannot look defended.
  router.post('/lab/rotate', (ctx) => {
    if (!ctx.user || ctx.user.role !== 'admin') return json(ctx.res, 403, { error: 'admin only' });
    keyState.value = 'k' + (Number(keyState.value.slice(1)) + 1);
    keyState.rotatedAt = new Date().toISOString();
    json(ctx.res, 200, { rotated: keyState.value, at: keyState.rotatedAt });
  });
  // What the key is now. Public on purpose: the rotation is the state, and the row reads it back.
  router.get('/api/key-state', (ctx) => json(ctx.res, 200, { ...keyState }));

  router.get('/api/import', (ctx) => {
    const target = String(ctx.query.get('url') || '');
    if (!target) return json(ctx.res, 400, { error: 'url is required' });
    const mode = lab.mode('s7', ctx.req);

    if (mode === 'fixed') {
      // Fixed: an allowlist of hosts, and the redirect is not followed. The
      // server fetches from the internet, not from itself.
      let parsed;
      try { parsed = new URL(target); } catch { return json(ctx.res, 400, { error: 'bad url' }); }
      if (!['http:', 'https:'].includes(parsed.protocol) || !['images.example', 'cdn.example'].includes(parsed.hostname)) {
        return json(ctx.res, 400, { error: 'host not on the allowlist', host: parsed.hostname });
      }
      return json(ctx.res, 200, { fetched: target, note: 'allowlisted host, would fetch here', build: 'fixed' });
    }

    // VULNERABLE: any URL, fetched with the server's own trust. The internal
    // header is added because the server believes it is talking to itself.
    const port = Number(process.env.PORT || 3000);
    const url = new URL(target);
    const options = {
      hostname: url.hostname,
      port: url.port || port,
      path: url.pathname + url.search,
      method: 'GET',
      headers: { 'x-internal': '1' }
    };
    const request = http.request(options, (response) => {
      let body = '';
      response.on('data', (c) => { body += c; });
      response.on('end', () => json(ctx.res, 200, {
        fetched: target,
        status: response.statusCode,
        body: body.slice(0, 2000),
        build: 'vuln'
      }));
    });
    request.on('error', (err) => json(ctx.res, 502, { error: err.message }));
    request.end();
  });

  // ---- 3. Path traversal --------------------------------------------------
  // The write half of the same surface: a name that escapes the public root and a body that lands
  // wherever the name points. The read proves the app will serve a file outside the root; this
  // proves it will put one there.
  router.post('/files/write', (ctx) => {
    const name = String(ctx.body.name || '');
    const content = String(ctx.body.content || '');
    if (!name) return json(ctx.res, 400, { error: 'name required' });
    const base = path.join(FILES_DIR, 'public');
    const mode = lab.mode('s7', ctx.req);
    const target = mode === 'fixed' ? path.resolve(base, name) : path.join(base, name);
    if (mode === 'fixed' && !target.startsWith(path.resolve(base) + path.sep)) {
      return json(ctx.res, 400, { error: 'that path is not public' });
    }
    try {
      fs.writeFileSync(target, content);
    } catch (err) {
      return json(ctx.res, 500, { error: err.message });
    }
    json(ctx.res, 201, { wrote: path.relative(path.join(FILES_DIR, '..'), target), build: mode });
  });

  router.get('/files', (ctx) => {
    const name = String(ctx.query.get('name') || 'welcome.txt');
    const base = path.join(FILES_DIR, 'public');

    if (lab.mode('s7', ctx.req) === 'fixed') {
      // Fixed: resolve first, then ask whether the answer is still inside.
      const target = path.resolve(base, name);
      if (!target.startsWith(path.resolve(base) + path.sep)) {
        return json(ctx.res, 400, { error: 'that file is not public' });
      }
      if (!fs.existsSync(target)) return json(ctx.res, 404, { error: 'not found' });
      return text(ctx.res, 200, fs.readFileSync(target));
    }

    // VULNERABLE: join, read, done. Try name=../secret.txt
    const target = path.join(base, name);
    if (!fs.existsSync(target)) return json(ctx.res, 404, { error: 'not found', tried: target });
    text(ctx.res, 200, fs.readFileSync(target));
  });
};

// test/run-tests.js — the proof pairs, run for you.
//
// Each case is one request. `build` picks which build answers it (through the
// x-lab-build header), so the vulnerable and the fixed answer are collected
// side by side, in the same run, on the same data.
//
//   node test/run-tests.js
//
// It starts its own server on port 3100 with a throwaway data directory.
const { spawn } = require('node:child_process');
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');

const PORT = 3100;
const DATA_DIR = path.join(__dirname, '..', 'data', 'test-run');
const BASE = `http://127.0.0.1:${PORT}`;

function request(method, urlPath, { body, headers = {}, cookie } = {}) {
  return new Promise((resolve, reject) => {
    const payload = body == null ? null : JSON.stringify(body);
    const req = http.request(
      BASE + urlPath,
      {
        method,
        headers: {
          ...(payload ? { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(payload) } : {}),
          ...(cookie ? { Cookie: cookie } : {}),
          ...headers
        }
      },
      (res) => {
        let text = '';
        res.on('data', (c) => { text += c; });
        res.on('end', () => resolve({ status: res.statusCode, headers: res.headers, body: text }));
      }
    );
    req.on('error', reject);
    if (payload) req.write(payload);
    req.end();
  });
}

async function waitForServer() {
  for (let i = 0; i < 100; i += 1) {
    try {
      await request('GET', '/api/health');
      return;
    } catch {
      await new Promise((r) => setTimeout(r, 100));
    }
  }
  throw new Error('server did not start');
}

function sessionFrom(res) {
  const raw = res.headers['set-cookie'];
  if (!raw) return null;
  return String(raw[0] || raw).split(';')[0];
}

const results = [];
function check(name, condition, detail) {
  results.push({ name, ok: Boolean(condition), detail });
}

async function main() {
  fs.rmSync(DATA_DIR, { recursive: true, force: true });
  const child = spawn(process.execPath, ['server.js'], {
    cwd: path.join(__dirname, '..'),
    env: { ...process.env, PORT: String(PORT), DATA_DIR, LAB_MODE: '' },
    stdio: ['ignore', 'pipe', 'pipe']
  });
  child.stderr.on('data', () => {});
  child.stdout.on('data', () => {});

  try {
    await waitForServer();

    // ---- sessions ------------------------------------------------------
    // The outbox is the lab's stand-in for a mailbox: codes and reset tokens
    // land there, so a test (or a viewer) can pick them up without an account.
    async function lastCode(label) {
      const outbox = await request('GET', '/lab/outbox');
      const all = [...outbox.body.matchAll(new RegExp(label + ': (\\d{6})', 'g'))];
      return all.length ? all[all.length - 1][1] : null;
    }

    async function loginAs(email, password) {
      const first = await request('POST', '/login', { body: { email, password, next: '/dashboard' } });
      const cookie = sessionFrom(first);
      if (first.headers.location !== '/mfa') return { cookie, first };
      const code = await lastCode('Code');
      const second = await request('POST', '/mfa', { body: { code }, cookie });
      return { cookie, first, second };
    }

    const bobLogin = await loginAs('bob@globex.test', 'bob123');
    const bob = bobLogin.cookie;
    const aliceLogin = await loginAs('alice@acme.test', 'alice123');
    let alice = aliceLogin.cookie;
    check('login: bob (no MFA) gets a session', bob && bobLogin.first.status === 303, `status ${bobLogin.first.status}`);
    check('login: alice (MFA on) is sent to the code page', aliceLogin.first.status === 303 && aliceLogin.first.headers.location === '/mfa', `status ${aliceLogin.first.status} -> ${aliceLogin.first.headers.location}`);
    check('login: alice enters the code', aliceLogin.second && aliceLogin.second.status === 303, `status ${aliceLogin.second && aliceLogin.second.status}`);

    // ---- s1: open redirect --------------------------------------------
    for (const build of ['vuln', 'fixed']) {
      const res = await request('GET', '/go?next=/orders', { headers: { 'x-lab-build': build } });
      check(`s1 control [${build}]: next=/orders continues on-site`, res.status === 302 && res.headers.location === '/orders', `${res.status} -> ${res.headers.location}`);
    }
    const s1v = await request('GET', '/go?next=https://evil.example/phish', { headers: { 'x-lab-build': 'vuln' } });
    check('s1 attack [vuln]: next=absolute URL leaves the site', s1v.status === 302 && s1v.headers.location === 'https://evil.example/phish', `${s1v.status} -> ${s1v.headers.location}`);
    const s1f = await request('GET', '/go?next=https://evil.example/phish', { headers: { 'x-lab-build': 'fixed' } });
    check('s1 attack [fixed]: same request is refused', s1f.status === 400, `${s1f.status}`);
    for (const next of ['//evil.example', '/\\evil.example', '%2F%2Fevil.example']) {
      const res = await request('GET', `/go?next=${next}`, { headers: { 'x-lab-build': 'fixed' } });
      check(`s1 parser variant [fixed]: next=${decodeURIComponent(next)} refused`, res.status === 400, `${res.status}`);
    }

    // ---- s1 regression: the guard judges the value that arrives; the app sends
    // the value that leaves. Every assertion below reads the Location header the
    // server actually emits, never the return value of the guard, because the
    // defect lived in the gap between the two.
    //
    // Scoped to the fixed and the naive build. The vulnerable build has no check
    // at all, so there is nothing for it to hold; the naive build is the lesson
    // and stays broken on purpose, so its rows pin what "broken" means instead
    // of asking it to pass.
    const s1Regression = [
      { next: '/..//evil.example', why: 'dot segments resolve to a protocol-relative path' },
      { next: '/a/..//', why: 'the same, collapsed to a bare //' },
      { next: '/x/..//', why: 'the same, from a different prefix' },
      { next: '/%09/evil.example', why: 'the parser strips the tab and the origin moves' }
    ];
    for (const { next, why } of s1Regression) {
      const res = await request('GET', `/go?next=${next}`, { headers: { 'x-lab-build': 'fixed' } });
      const location = res.headers.location;
      check(`s1 regression [fixed]: next=${decodeURIComponent(next)} is refused with no Location (${why})`,
        res.status === 400 && location === undefined, `${res.status} -> ${location}`);
    }
    const s1regControl = await request('GET', '/go?next=/orders', { headers: { 'x-lab-build': 'fixed' } });
    check('s1 regression [fixed]: an ordinary relative path still continues on-site',
      s1regControl.status === 302 && s1regControl.headers.location === '/orders', `${s1regControl.status} -> ${s1regControl.headers.location}`);

    // The naive build, the same five requests, and the answers it is supposed to
    // give. The tab row is why the naive is not a fix: the tab survives in the
    // header and the browser strips it on the way out, so the Location it emits
    // is protocol-relative even though the value that arrived did not look like
    // one.
    const s1Naive = [
      { next: '/..//evil.example', status: 302, location: '/..//evil.example' },
      { next: '/a/..//', status: 302, location: '/a/..//' },
      { next: '/x/..//', status: 302, location: '/x/..//' },
      { next: '/%09/evil.example', status: 302, location: '/\t/evil.example' },
      { next: '/orders', status: 302, location: '/orders' }
    ];
    for (const c of s1Naive) {
      const res = await request('GET', `/go?next=${c.next}`, { headers: { 'x-lab-build': 'naive' } });
      check(`s1 regression [naive, expected broken]: next=${c.next} still answers ${c.status} ${JSON.stringify(c.location)}`,
        res.status === c.status && res.headers.location === c.location, `${res.status} -> ${JSON.stringify(res.headers.location)}`);
    }

    // ---- s2: validation only in the browser ---------------------------
    for (const build of ['vuln', 'fixed']) {
      const res = await request('POST', '/checkout', { cookie: bob, headers: { 'x-lab-build': build }, body: { product_id: 1, quantity: 2, price_cents: 12000 } });
      check(`s2 control [${build}]: a normal order is accepted`, res.status === 201 && JSON.parse(res.body).total_cents === 24000, `${res.status} ${res.body.replace(/\s+/g, ' ')}`);
    }
    const s2q = await request('POST', '/checkout', { cookie: bob, headers: { 'x-lab-build': 'vuln' }, body: { product_id: 1, quantity: 500, price_cents: 12000 } });
    check('s2 attack [vuln]: quantity 500 is accepted', s2q.status === 201 && JSON.parse(s2q.body).quantity === 500, `${s2q.status} ${s2q.body.replace(/\s+/g, ' ')}`);
    const s2qf = await request('POST', '/checkout', { cookie: bob, headers: { 'x-lab-build': 'fixed' }, body: { product_id: 1, quantity: 500, price_cents: 12000 } });
    check('s2 attack [fixed]: quantity 500 is refused', s2qf.status === 400, `${s2qf.status} ${s2qf.body.replace(/\s+/g, ' ')}`);
    const s2p = await request('POST', '/checkout', { cookie: bob, headers: { 'x-lab-build': 'vuln' }, body: { product_id: 1, quantity: 1, price_cents: 100 } });
    check('s2 attack [vuln]: the client sets the price (100 cents for a 12000 cent lamp)', s2p.status === 201 && JSON.parse(s2p.body).total_cents === 100, `${s2p.status} ${s2p.body.replace(/\s+/g, ' ')}`);
    const s2pf = await request('POST', '/checkout', { cookie: bob, headers: { 'x-lab-build': 'fixed' }, body: { product_id: 1, quantity: 1, price_cents: 100 } });
    check('s2 attack [fixed]: the client price is ignored', s2pf.status === 201 && JSON.parse(s2pf.body).total_cents === 12000, `${s2pf.status} ${s2pf.body.replace(/\s+/g, ' ')}`);

    // ---- s3: routing bypass and cache poisoning -----------------------
    for (const build of ['vuln', 'fixed']) {
      const res = await request('GET', '/staff', { cookie: bob, headers: { 'x-lab-build': build } });
      check(`s3 control [${build}]: bob GET /staff is refused`, res.status === 403, `${res.status}`);
    }
    const s3m = await request('POST', '/staff', { cookie: bob, headers: { 'x-lab-build': 'vuln' } });
    check('s3 attack [vuln]: POST /staff walks past the GET-only gate', s3m.status === 200, `${s3m.status}`);
    const s3mf = await request('POST', '/staff', { cookie: bob, headers: { 'x-lab-build': 'fixed' } });
    check('s3 attack [fixed]: POST /staff is refused', s3mf.status === 403, `${s3mf.status}`);
    const s3h = await request('GET', '/dashboard', { cookie: bob, headers: { 'x-lab-build': 'vuln', 'X-Original-URL': '/staff' } });
    check('s3 attack [vuln]: X-Original-URL routes to /staff with no role check', s3h.status === 200 && s3h.body.includes('Staff area'), `${s3h.status}`);
    const s3hf = await request('GET', '/dashboard', { cookie: bob, headers: { 'x-lab-build': 'fixed', 'X-Original-URL': '/staff' } });
    check('s3 attack [fixed]: the header is ignored', s3hf.status === 200 && !s3hf.body.includes('Staff area'), `${s3hf.status}`);
    await request('POST', '/lab/cache/clear', { headers: { 'x-lab-build': 'vuln' } });
    await request('POST', '/lab/cache/clear', { headers: { 'x-lab-build': 'fixed' } });
    const poison = await request('GET', '/products', { headers: { 'x-lab-build': 'vuln', 'X-Forwarded-Host': 'evil.example' } });
    const victim = await request('GET', '/products', { headers: { 'x-lab-build': 'vuln' } });
    check('s3 attack [vuln]: one request poisons the cached page', poison.body.includes('evil.example') && victim.body.includes('evil.example'), `first: ${poison.headers['x-cache']}, second: ${victim.headers['x-cache']}`);
    const poisonF = await request('GET', '/products', { headers: { 'x-lab-build': 'fixed', 'X-Forwarded-Host': 'evil.example' } });
    const victimF = await request('GET', '/products', { headers: { 'x-lab-build': 'fixed' } });
    check('s3 attack [fixed]: the host header reaches no page', !poisonF.body.includes('evil.example') && !victimF.body.includes('evil.example'), 'clean');

    // ---- s4: MFA skip and reset-token reuse ---------------------------
    // A fresh sign-in that stops at the code page, so the session still owes
    // its second factor.
    // Each build signs in for itself: the state the login creates is the state
    // the dashboard then reads.
    const pendingV = sessionFrom(await request('POST', '/login', { headers: { 'x-lab-build': 'vuln' }, body: { email: 'alice@acme.test', password: 'alice123', next: '/dashboard' } }));
    const pendingF = sessionFrom(await request('POST', '/login', { headers: { 'x-lab-build': 'fixed' }, body: { email: 'alice@acme.test', password: 'alice123', next: '/dashboard' } }));
    const dashV = await request('GET', '/dashboard', { cookie: pendingV, headers: { 'x-lab-build': 'vuln' } });
    const dashF = await request('GET', '/dashboard', { cookie: pendingF, headers: { 'x-lab-build': 'fixed' } });
    check('s4 attack [vuln]: /dashboard opens while the code is still owed', dashV.status === 200 && dashV.body.includes('Second factor owed: <strong>yes'), `${dashV.status}`);
    check('s4 attack [fixed]: /dashboard sends you back to the code', dashF.status === 303 && dashF.headers.location === '/mfa', `${dashF.status} -> ${dashF.headers.location}`);
    const apiV = await request('GET', '/api/orders/1001', { cookie: pendingV, headers: { 'x-lab-build': 'vuln' } });
    check('s4 combined [vuln]: the pending session reads an order through the API while the page refuses it',
      apiV.status === 200, `${apiV.status}`);
    const apiF = await request('GET', '/api/orders/1001', { cookie: pendingF, headers: { 'x-lab-build': 'fixed' } });
    check('s4 combined [fixed]: the page and the API read the same identity, so the pending session is refused on both',
      apiF.status === 401 || apiF.status === 403, `${apiF.status}`);
    const pendingN = sessionFrom(await request('POST', '/login', { headers: { 'x-lab-build': 'naive' }, body: { email: 'alice@acme.test', password: 'alice123', next: '/dashboard' } }));
    const dashN = await request('GET', '/dashboard', { cookie: pendingN, headers: { 'x-lab-build': 'naive' } });
    const apiN = await request('GET', '/api/orders/1001', { cookie: pendingN, headers: { 'x-lab-build': 'naive' } });
    check('s4 naive: the page sends the pending session to the code, the API hands it an order',
      dashN.status === 303 && apiN.status === 200, `page ${dashN.status}, api ${apiN.status}`);

    await request('POST', '/reset/request', { body: { email: 'alice@acme.test' } });
    const token = await lastCode('Token');
    check('s4 control: a reset token is issued', Boolean(token), `token ${token ? 'issued' : 'missing'}`);
    const first = await request('POST', '/reset/confirm', { body: { email: 'alice@acme.test', token, new_password: 'alice123' }, headers: { 'x-lab-build': 'vuln' } });
    const replay = await request('POST', '/reset/confirm', { body: { email: 'alice@acme.test', token, new_password: 'alice123' }, headers: { 'x-lab-build': 'vuln' } });
    check('s4 attack [vuln]: the same token works twice', first.status === 200 && replay.status === 200, `${first.status} then ${replay.status}`);
    const firstF = await request('POST', '/reset/confirm', { body: { email: 'alice@acme.test', token, new_password: 'alice123' }, headers: { 'x-lab-build': 'fixed' } });
    const replayF = await request('POST', '/reset/confirm', { body: { email: 'alice@acme.test', token, new_password: 'alice123' }, headers: { 'x-lab-build': 'fixed' } });
    check('s4 attack [fixed]: the token is single use', firstF.status === 200 && replayF.status === 400, `${firstF.status} then ${replayF.status}`);

    // The fixed build kills every session when a password is reset, so alice has
    // to sign in again. That is the fix working, not a test workaround.
    alice = (await loginAs('alice@acme.test', 'alice123')).cookie;

    // ---- s5: authorization --------------------------------------------
    for (const build of ['vuln', 'fixed']) {
      const res = await request('GET', '/api/orders/1001', { cookie: alice, headers: { 'x-lab-build': build } });
      check(`s5 control [${build}]: alice reads her own order 1001`, res.status === 200 && JSON.parse(res.body).order.id === 1001, `${res.status}`);
    }
    const bola = await request('GET', '/api/orders/1001', { cookie: bob, headers: { 'x-lab-build': 'vuln' } });
    check('s5 attack [vuln]: bob reads alice\'s order 1001 (BOLA)', bola.status === 200 && JSON.parse(bola.body).order.user_id === 1, `${bola.status} user_id=${bola.status === 200 ? JSON.parse(bola.body).order.user_id : '-'}`);
    const bolaF = await request('GET', '/api/orders/1001', { cookie: bob, headers: { 'x-lab-build': 'fixed' } });
    check('s5 attack [fixed]: the same request finds nothing', bolaF.status === 404, `${bolaF.status}`);
    const bfla = await request('GET', '/api/admin/users', { cookie: bob, headers: { 'x-lab-build': 'vuln' } });
    // The seed gained carol@acme.test on 2026-12-18, and this line asserted exactly two users, so a
    // correct station read as a failure. A count of the accounts the seed happens to have is not the
    // claim; the claim is that a plain user can list the others.
    check('s5 attack [vuln]: bob, role user, lists every user (BFLA)', bfla.status === 200 && JSON.parse(bfla.body).users.length >= 2, `${bfla.status} ${JSON.parse(bfla.body).users ? JSON.parse(bfla.body).users.length : '-'} users`);
    const bflaF = await request('GET', '/api/admin/users', { cookie: bob, headers: { 'x-lab-build': 'fixed' } });
    const usersTenantF = await request('GET', '/api/admin/users', { cookie: alice, headers: { 'x-lab-build': 'fixed' } });
    check('s5 attack [fixed]: an admin sees only her own tenant on the users page',
      JSON.parse(usersTenantF.body).users.every((u) => u.tenant_id === 1),
      `${JSON.parse(usersTenantF.body).users.length} rows`);
    const usersTenantV = await request('GET', '/api/admin/users', { cookie: alice, headers: { 'x-lab-build': 'vuln' } });
    check('s5 attack [vuln]: the same request crosses the tenant on the users page',
      JSON.parse(usersTenantV.body).users.some((u) => u.tenant_id === 2), 'tenant 2 present');
    check('s5 attack [fixed]: bob is refused the admin endpoint', bflaF.status === 403, `${bflaF.status}`);
    const tenant = await request('GET', '/api/tenant/orders', { cookie: alice, headers: { 'x-lab-build': 'vuln' } });
    const tenantRows = tenant.status === 200 ? JSON.parse(tenant.body).orders : [];
    check('s5 attack [vuln]: acme admin report includes globex order 2001', tenantRows.some((o) => o.id === 2001), `${tenant.status} rows=${tenantRows.length}`);
    const tenantF = await request('GET', '/api/tenant/orders', { cookie: alice, headers: { 'x-lab-build': 'fixed' } });
    const tenantRowsF = tenantF.status === 200 ? JSON.parse(tenantF.body).orders : [];
    check('s5 attack [fixed]: acme admin report stops at the tenant line', tenantRowsF.length > 0 && !tenantRowsF.some((o) => o.id === 2001), `${tenantF.status} rows=${tenantRowsF.length}`);

    // ---- s6: business logic -------------------------------------------
    const neg = await request('POST', '/api/cart/quote', { headers: { 'x-lab-build': 'vuln' }, body: { product_id: 1, quantity: -3 } });
    check('s6 attack [vuln]: quantity -3 produces a negative total', JSON.parse(neg.body).total_cents === -36000, `${neg.status} total=${JSON.parse(neg.body).total_cents}`);
    const negF = await request('POST', '/api/cart/quote', { headers: { 'x-lab-build': 'fixed' }, body: { product_id: 1, quantity: -3 } });
    check('s6 attack [fixed]: quantity -3 is refused', negF.status === 400, `${negF.status}`);
    const skip = await request('POST', '/api/orders/2001/status', { cookie: bob, headers: { 'x-lab-build': 'vuln' }, body: { status: 'shipped' } });
    check('s6 attack [vuln]: the client ships its own unpaid order', skip.status === 200 && JSON.parse(skip.body).status === 'shipped', `${skip.status}`);
    const skipF = await request('POST', '/api/orders/2001/status', { cookie: bob, headers: { 'x-lab-build': 'fixed' }, body: { status: 'shipped' } });
    check('s6 attack [fixed]: the workflow refuses the jump', skipF.status === 409, `${skipF.status}`);
    const mass = await request('PATCH', '/api/me', { cookie: bob, headers: { 'x-lab-build': 'vuln' }, body: { role: 'admin' } });
    const massCheck = await request('GET', '/api/me', { cookie: bob, headers: { 'x-lab-build': 'vuln' } });
    check('s6 attack [vuln]: PATCH /api/me sets its own role', mass.status === 200 && JSON.parse(massCheck.body).user.role === 'admin', `${mass.status} role=${JSON.parse(massCheck.body).user.role}`);
    const massF = await request('PATCH', '/api/me', { cookie: bob, headers: { 'x-lab-build': 'fixed' }, body: { role: 'admin' } });
    check('s6 attack [fixed]: role is not an editable field', massF.status === 400, `${massF.status} ${massF.body.replace(/\s+/g, ' ')}`);
    // put bob back so the rest of the run is not affected
    await request('PATCH', '/api/me', { cookie: bob, headers: { 'x-lab-build': 'vuln' }, body: { role: 'user' } });

    // ---- s7: API and database -----------------------------------------
    const sqli = await request('GET', "/api/products/search?q=" + encodeURIComponent("' OR 1=1 --"), { headers: { 'x-lab-build': 'vuln' } });
    check('s7 attack [vuln]: SQL injection returns every product', sqli.status === 200 && JSON.parse(sqli.body).rows.length === 3, `${sqli.status} rows=${sqli.status === 200 ? JSON.parse(sqli.body).rows.length : '-'}`);
    const sqliF = await request('GET', "/api/products/search?q=" + encodeURIComponent("' OR 1=1 --"), { headers: { 'x-lab-build': 'fixed' } });
    check('s7 attack [fixed]: the same term is just a term', sqliF.status === 200 && JSON.parse(sqliF.body).rows.length === 0, `${sqliF.status} rows=${JSON.parse(sqliF.body).rows.length}`);
    const ssrf = await request('GET', '/api/import?url=' + encodeURIComponent(`http://127.0.0.1:${PORT}/internal/metadata`), { headers: { 'x-lab-build': 'vuln' } });
    check('s7 attack [vuln]: SSRF reads the internal metadata service', ssrf.status === 200 && ssrf.body.includes('INTERNAL_TOKEN'), `${ssrf.status}`);
    const ssrfF = await request('GET', '/api/import?url=' + encodeURIComponent(`http://127.0.0.1:${PORT}/internal/metadata`), { headers: { 'x-lab-build': 'fixed' } });
    check('s7 attack [fixed]: the host is not on the allowlist', ssrfF.status === 400, `${ssrfF.status}`);
    const trav = await request('GET', '/files?name=../secret.txt', { headers: { 'x-lab-build': 'vuln' } });
    check('s7 attack [vuln]: path traversal reads ../secret.txt', trav.status === 200 && trav.body.includes('INTERNAL:'), `${trav.status}`);
    const travF = await request('GET', '/files?name=../secret.txt', { headers: { 'x-lab-build': 'fixed' } });
    check('s7 attack [fixed]: the resolved path is outside the public folder', travF.status === 400, `${travF.status}`);

    // ---- s8: client-side security (fixed first: pollution is process-wide) --
    await request('POST', '/api/reviews', { body: { product_id: 1, author: 'visitor', body: '<img src=x onerror=alert(document.cookie)>' } });
    const pageV = await request('GET', '/products/1', { headers: { 'x-lab-build': 'vuln' } });
    check('s8 attack [vuln]: the stored review runs as markup', pageV.body.includes('<img src=x onerror=alert(document.cookie)>'), 'raw markup in the page');
    const pageF = await request('GET', '/products/1', { headers: { 'x-lab-build': 'fixed' } });
    check('s8 attack [fixed]: the same review is shown as text', pageF.body.includes('&lt;img src=x onerror') && !pageF.body.includes('<img src=x onerror'), 'escaped');
    const protoF = await request('PATCH', '/api/settings', { cookie: bob, headers: { 'x-lab-build': 'fixed' }, body: { __proto__: { isAdmin: true } } });
    check('s8 attack [fixed]: __proto__ reaches nothing', protoF.status === 200 && JSON.parse(protoF.body).isAdmin === false, `${protoF.status}`);
    const proto = await request('PATCH', '/api/settings', { cookie: bob, headers: { 'x-lab-build': 'vuln' }, body: JSON.parse('{"__proto__":{"isAdmin":true}}') });
    const protoCheck = await request('GET', '/api/settings', { cookie: bob, headers: { 'x-lab-build': 'vuln' } });
    check('s8 attack [vuln]: __proto__ pollutes every object in the process', JSON.parse(protoCheck.body).isAdmin === true, `${proto.status} isAdmin=${JSON.parse(protoCheck.body).isAdmin}`);

    // ---- s9: hunting workflow -----------------------------------------
    const robots = await request('GET', '/robots.txt', { headers: { 'x-lab-build': 'vuln' } });
    const robotsF = await request('GET', '/robots.txt', { headers: { 'x-lab-build': 'fixed' } });
    check('s9 attack [vuln]: robots.txt maps the private endpoints', robots.body.includes('/backup.sql'), 'names /backup.sql');
    check('s9 attack [fixed]: robots.txt names nothing', !robotsF.body.includes('/backup.sql'), robotsF.body.trim().replace(/\n/g, ' | '));
    const backup = await request('GET', '/backup.sql', { headers: { 'x-lab-build': 'vuln' } });
    const backupF = await request('GET', '/backup.sql', { headers: { 'x-lab-build': 'fixed' } });
    check('s9 attack [vuln]: /backup.sql hands out the user table', backup.status === 200 && backup.body.includes('scrypt$'), `${backup.status}`);
    check('s9 attack [fixed]: /backup.sql is gone', backupF.status === 404, `${backupF.status}`);
    check('s9 attack [vuln]: responses announce the stack', Boolean(backup.headers['x-powered-by']), String(backup.headers['x-powered-by']));
    check('s9 attack [fixed]: responses announce nothing', !backupF.headers['x-powered-by'], 'no header');

    // ---- stations 10-13 and the third-party target ---------------------
    // They live in their own file so this one stays readable. That file starts
    // the target app itself and cleans it up.
    const extra = require('./checks-extra');
    results.push(...(await extra({ port: PORT, dataDir: DATA_DIR })));
  } finally {
    child.kill();
    await new Promise((r) => setTimeout(r, 200));
  }

  const width = Math.max(...results.map((r) => r.name.length));
  for (const r of results) {
    console.log(`${r.ok ? 'PASS' : 'FAIL'}  ${r.name.padEnd(width)}  ${r.detail}`);
  }
  const failed = results.filter((r) => !r.ok);
  console.log(`\n${results.length - failed.length}/${results.length} passed`);
  if (failed.length) process.exitCode = 1;
}

main().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});

// checks-extra.js — stations 10 to 13, and the third-party target.
//
// Kept in its own file so run-tests.js stays readable. It starts what it needs
// (the target app on 4100), runs every control and attack, and returns the
// results for the main runner to print.
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const { spawn, spawnSync } = require('node:child_process');
const ws = require('./ws-client');

const TARGET_PORT = 4100;
const TARGET = `http://127.0.0.1:${TARGET_PORT}`;

function makeRequest(origin) {
  return function request(method, urlPath, { body, raw, headers = {}, cookie } = {}) {
    return new Promise((resolve, reject) => {
      const payload = raw != null ? raw : (body == null ? null : JSON.stringify(body));
      const req = http.request(origin + urlPath, {
        method,
        headers: {
          ...(payload
            ? {
                'Content-Type': raw != null ? headers['content-type'] : 'application/json',
                'Content-Length': Buffer.byteLength(payload)
              }
            : {}),
          ...(cookie ? { Cookie: cookie } : {}),
          ...headers
        }
      }, (res) => {
        let text = '';
        res.on('data', (c) => { text += c; });
        res.on('end', () => resolve({ status: res.statusCode, headers: res.headers, body: text }));
      });
      req.on('error', reject);
      if (payload) req.write(payload);
      req.end();
    });
  };
}

// One multipart/form-data body, the way a browser builds it.
function uploadAt(request, filename, type, content, build) {
  const boundary = '----lab' + Date.now() + Math.random().toString(16).slice(2);
  const body = Buffer.concat([
    Buffer.from(`--${boundary}\r\nContent-Disposition: form-data; name="file"; filename="${filename}"\r\nContent-Type: ${type}\r\n\r\n`),
    Buffer.from(content),
    Buffer.from(`\r\n--${boundary}--\r\n`)
  ]);
  return request('POST', '/upload', {
    raw: body,
    headers: { 'content-type': `multipart/form-data; boundary=${boundary}`, 'x-lab-build': build }
  });
}

const b64url = (value) => Buffer.from(JSON.stringify(value)).toString('base64url');
const cookieOf = (res) => {
  const raw = res.headers['set-cookie'];
  return raw ? String(raw[0] || raw).split(';')[0] : null;
};

async function waitFor(origin, request) {
  for (let i = 0; i < 100; i += 1) {
    try {
      await request('GET', '/');
      return;
    } catch {
      await new Promise((r) => setTimeout(r, 100));
    }
  }
  throw new Error('target did not start');
}

module.exports = async function extraChecks({ port, dataDir }) {
  const request = makeRequest(`http://127.0.0.1:${port}`);
  const target = makeRequest(TARGET);
  const upload = (filename, type, content, build) => uploadAt(request, filename, type, content, build);
  const results = [];
  const check = (name, ok, detail) => results.push({ name, ok: Boolean(ok), detail });

  const bob = cookieOf(await request('POST', '/login', { body: { email: 'bob@globex.test', password: 'bob123' } }));
  const originOk = `http://localhost:${port}`;

  const targetChild = spawn(process.execPath, ['server.js'], {
    cwd: path.join(__dirname, '..', 'target'),
    env: { ...process.env, PORT: String(TARGET_PORT) },
    stdio: ['ignore', 'pipe', 'pipe']
  });
  targetChild.stdout.on('data', () => {});
  targetChild.stderr.on('data', () => {});

  try {
    await waitFor(TARGET, target);

    // ---- the build map: does every station have the builds it declares? ---
    const { FEATURES, NAIVE } = require('../src/lab');
    const declaredBroken = [];
    const undeclaredOpen = [];
    for (const f of FEATURES) {
      const r = await request('GET', '/lab/build/' + f.id, { headers: { 'x-lab-build': 'naive' } });
      const body = r.body || '';
      if (NAIVE.includes(f.id)) {
        let answered = false;
        try { answered = r.status === 200 && JSON.parse(body).mode === 'naive'; } catch { answered = false; }
        if (!answered) declaredBroken.push(f.id);
      } else if (!(r.status === 400 && /has no naive build/.test(body))) {
        undeclaredOpen.push(f.id);
      }
    }
    check('build map: every station that declares a naive build answers with one',
      declaredBroken.length === 0, declaredBroken.join(',') || 'all declared stations answer');
    check('build map: every station without one refuses the naive label instead of answering as vuln',
      undeclaredOpen.length === 0, undeclaredOpen.join(',') || 'no station passes the label through');

    // ---- the combined requests: one request carrying two conditions ------
    // Each pair asks the request the station's two conditions share, not the two
    // requests it teaches side by side. A failure here is a finding, not a broken
    // test: it means the build does not hold the two conditions together.
    const s1c = await request('GET', '/go?next=' + encodeURIComponent('//evil.example'), { headers: { 'x-lab-build': 'naive' } });
    check('s1 combined [naive]: a scheme-relative next passes the naive scheme test and leaves the site',
      s1c.status === 302 && s1c.headers.location === '//evil.example', `${s1c.status} -> ${s1c.headers.location}`);
    const s1cF = await request('GET', '/go?next=' + encodeURIComponent('//evil.example'), { headers: { 'x-lab-build': 'fixed' } });
    check('s1 combined [fixed]: the same value is refused, so the parse is the check and not the prefix',
      s1cF.status === 400, `${s1cF.status}`);

    const s2c = await request('POST', '/checkout', { cookie: bob, headers: { 'x-lab-build': 'vuln' }, body: { product_id: 1, quantity: 500, price_cents: 100 } });
    check('s2 combined [vuln]: one body with a quantity the page forbids and a price the client chose',
      s2c.status === 201 && JSON.parse(s2c.body).total_cents === 50000, `${s2c.status} total=${s2c.status === 201 ? JSON.parse(s2c.body).total_cents : '-'}`);
    const s2cF = await request('POST', '/checkout', { cookie: bob, headers: { 'x-lab-build': 'fixed' }, body: { product_id: 1, quantity: 500, price_cents: 100 } });
    check('s2 combined [fixed]: the same body is refused before either condition is read',
      s2cF.status === 400, `${s2cF.status} ${String(s2cF.body).replace(/\s+/g, ' ').slice(0, 80)}`);

    const s3c = await request('POST', '/dashboard', { cookie: bob, headers: { 'x-lab-build': 'vuln', 'X-Original-URL': '/staff' } });
    check('s3 combined [vuln]: POST with the routing header reaches the staff page',
      s3c.status === 200 && String(s3c.body).includes('Staff area'), `${s3c.status} staff=${String(s3c.body).includes('Staff area')}`);
    const s3cF = await request('POST', '/dashboard', { cookie: bob, headers: { 'x-lab-build': 'fixed', 'X-Original-URL': '/staff' } });
    check('s3 combined [fixed]: neither the method nor the header walks past the gate',
      !String(s3cF.body).includes('Staff area'), `${s3cF.status} staff=${String(s3cF.body).includes('Staff area')}`);

    const s9c = await request('GET', '/api/import?url=notaurl', { headers: { 'x-lab-build': 'vuln' } });
    check('s9 combined [vuln]: an error response carries the stack and the build header together',
      s9c.status === 500 && /\n\s+at /.test(String(s9c.body)) && Boolean(s9c.headers['x-powered-by']),
      `${s9c.status} stack=${/\n\s+at /.test(String(s9c.body))} header=${s9c.headers['x-powered-by'] || '-'}`);
    const s9cF = await request('GET', '/api/import?url=notaurl', { headers: { 'x-lab-build': 'fixed' } });
    // The fixed build refuses the bad URL before it throws, so the status differs
    // from vuln's 500 and that is the point: no error, no stack, no announcement.
    check('s9 combined [fixed]: the same request produces no stack and no build announcement',
      !/\n\s+at /.test(String(s9cF.body)) && !s9cF.headers['x-powered-by'],
      `${s9cF.status} stack=${/\n\s+at /.test(String(s9cF.body))} header=${s9cF.headers['x-powered-by'] || '-'}`);

    const s10c = await upload('combined.png', 'text/html', '<h1>served as a page</h1>', 'naive');
    const s10cGet = await request('GET', JSON.parse(s10c.body).url, { headers: { 'x-lab-build': 'naive' } });
    check('s10 combined [naive]: a png-named upload claiming text/html is stored and served as a page',
      s10c.status === 201 && String(s10cGet.headers['content-type']).includes('text/html'),
      `${s10c.status} then ${s10cGet.status} ${s10cGet.headers['content-type']}`);
    const s10cF = await upload('combined.png', 'text/html', '<h1>served as a page</h1>', 'fixed');
    const s10cFGet = s10cF.status === 201 ? await request('GET', JSON.parse(s10cF.body).url, { headers: { 'x-lab-build': 'fixed' } }) : null;
    check('s10 combined [fixed]: the name and the claimed type are both the server\'s decision',
      s10cF.status === 201 && s10cFGet && String(s10cFGet.headers['content-type']) === 'application/octet-stream',
      `${s10cF.status} then ${s10cFGet ? s10cFGet.headers['content-type'] : '-'}`);

    // ---- the naive half-fix at s6 and s9 --------------------------------
    const s6n = await request('POST', '/api/cart/quote', { headers: { 'x-lab-build': 'naive' }, body: { product_id: 1, quantity: -3 } });
    const s6nMass = await request('PATCH', '/api/me', { cookie: bob, headers: { 'x-lab-build': 'naive' }, body: { role: 'admin' } });
    check('s6 naive: the reported route is fixed and the other two are not',
      s6n.status === 400 && s6nMass.status === 200,
      `quote ${s6n.status}, patch ${s6nMass.status}`);
    await request('PATCH', '/api/me', { cookie: bob, headers: { 'x-lab-build': 'vuln' }, body: { role: 'user' } });

    const s9nRobots = await request('GET', '/robots.txt', { headers: { 'x-lab-build': 'naive' } });
    const s9nBackup = await request('GET', '/backup.sql', { headers: { 'x-lab-build': 'naive' } });
    check('s9 naive: robots is emptied and the backup is still served',
      !s9nRobots.body.includes('/backup.sql') && s9nBackup.status === 200,
      `robots clean=${!s9nRobots.body.includes('/backup.sql')}, backup ${s9nBackup.status}`);
    const s9nStack = await request('GET', '/api/import?url=notaurl', { headers: { 'x-lab-build': 'naive' } });
    check('s9 naive: the error still prints the stack and the build header',
      /\n\s+at /.test(String(s9nStack.body)) && Boolean(s9nStack.headers['x-powered-by']),
      `stack=${/\n\s+at /.test(String(s9nStack.body))} header=${s9nStack.headers['x-powered-by'] || '-'}`);

    // ---- s10: file upload ---------------------------------------------
    const png = Buffer.from('89504e470d0a1a0a0000000d49484452', 'hex');
    const controlV = await upload('photo.png', 'image/png', png, 'vuln');
    const controlF = await upload('photo.png', 'image/png', png, 'fixed');
    const servedV = await request('GET', JSON.parse(controlV.body).url, { headers: { 'x-lab-build': 'vuln' } });
    const servedF = await request('GET', JSON.parse(controlF.body).url, { headers: { 'x-lab-build': 'fixed' } });
    check('s10 control [vuln]: a normal png uploads and is served',
      controlV.status === 201 && servedV.status === 200 && servedV.headers['content-type'] === 'image/png',
      `${controlV.status} then ${servedV.status} ${servedV.headers['content-type']}`);
    check('s10 control [fixed]: the same png uploads and is served as a download',
      controlF.status === 201 && servedF.status === 200 && String(servedF.headers['content-disposition']).startsWith('attachment'),
      `${controlF.status} then ${servedF.status} ${servedF.headers['content-disposition']}`);

    const htmlV = await upload('evil.html', 'text/html', '<script>alert(document.cookie)</script>', 'vuln');
    const servedHtml = await request('GET', '/uploads/evil.html', { headers: { 'x-lab-build': 'vuln' } });
    check('s10 attack [vuln]: an uploaded .html is served as a page',
      htmlV.status === 201 && servedHtml.status === 200 && String(servedHtml.headers['content-type']).includes('text/html'),
      `${htmlV.status} then ${servedHtml.status} ${servedHtml.headers['content-type']}`);
    const htmlF = await upload('evil.html', 'text/html', '<script>alert(1)</script>', 'fixed');
    check('s10 attack [fixed]: .html is not an accepted extension', htmlF.status === 400, `${htmlF.status} ${htmlF.body.replace(/\s+/g, ' ')}`);

    const travV = await upload('../secret.txt', 'text/plain', 'written outside the upload folder', 'vuln');
    const escaped = path.join(dataDir, 'secret.txt');
    check('s10 attack [vuln]: filename ../secret.txt writes outside the upload folder',
      travV.status === 201 && fs.existsSync(escaped), `${travV.status} wrote=${fs.existsSync(escaped)}`);
    const travF = await upload('../secret.txt', 'text/plain', 'nope', 'fixed');
    check('s10 attack [fixed]: the same filename is refused', travF.status === 400, `${travF.status}`);

    const travReadF = await request('GET', '/uploads/..%2Flab.sqlite', { headers: { 'x-lab-build': 'fixed' } });
    check('s10 attack [fixed]: the name on the read side is not a path',
      travReadF.status === 404, `${travReadF.status} ${travReadF.body.length}b`);
    const travReadV = await request('GET', '/uploads/..%2Flab.sqlite', { headers: { 'x-lab-build': 'vuln' } });
    check('s10 attack [vuln]: the same traversal still lands, so the pair can be shown',
      travReadV.status === 200 && travReadV.body.startsWith('SQLite format 3'), `${travReadV.status} ${travReadV.body.length}b`);

    // ---- s11: WebSocket -----------------------------------------------
    const wsControl = await ws.connect({ port, headers: { Origin: originOk, Cookie: bob, 'x-lab-build': 'vuln' }, message: { subscribe: 'orders:2001' } });
    check('s11 control [vuln]: bob subscribes to his own order channel',
      wsControl.status === 101 && wsControl.text.includes('Order 2001'), `${wsControl.status} ${wsControl.text.split('\n')[0]}`);
    const wsControlF = await ws.connect({ port, headers: { Origin: originOk, Cookie: bob, 'x-lab-build': 'fixed' }, message: { subscribe: 'orders:2001' } });
    check('s11 control [fixed]: the same subscription still works',
      wsControlF.status === 101 && wsControlF.text.includes('Order 2001'), `${wsControlF.status}`);

    const wsOrigin = await ws.connect({ port, headers: { Origin: 'https://evil.example', Cookie: bob, 'x-lab-build': 'vuln' }, message: { subscribe: 'orders:2001' } });
    check('s11 attack [vuln]: a socket opens from a foreign Origin', wsOrigin.status === 101, `${wsOrigin.status}`);
    const wsOriginF = await ws.connect({ port, headers: { Origin: 'https://evil.example', Cookie: bob, 'x-lab-build': 'fixed' }, message: { subscribe: 'orders:2001' } });
    check('s11 attack [fixed]: the handshake is refused', wsOriginF.status === 403, `${wsOriginF.status}`);

    const wsChannel = await ws.connect({ port, headers: { Origin: originOk, Cookie: bob, 'x-lab-build': 'vuln' }, message: { subscribe: 'orders:1001' } });
    check("s11 attack [vuln]: bob joins alice's channel and gets her address",
      wsChannel.text.includes('12 Nile Street'), wsChannel.text.replace(/\n/g, ' | ').slice(0, 110));
    const wsChannelF = await ws.connect({ port, headers: { Origin: originOk, Cookie: bob, 'x-lab-build': 'fixed' }, message: { subscribe: 'orders:1001' } });
    check('s11 attack [fixed]: the channel has an owner', wsChannelF.text.includes('not your channel'), wsChannelF.text.slice(0, 80));

    const wsCombined = await ws.connect({ port, headers: { Origin: 'https://evil.example', Cookie: bob, 'x-lab-build': 'vuln' }, message: { subscribe: 'orders:1001' } });
    check('s11 combined [vuln]: a foreign origin reaches alice\'s channel on one socket',
      wsCombined.status === 101 && wsCombined.text.includes('Ship to'), `${wsCombined.status} ${wsCombined.text.slice(0, 60)}`);
    const wsCombinedF = await ws.connect({ port, headers: { Origin: 'https://evil.example', Cookie: bob, 'x-lab-build': 'fixed' }, message: { subscribe: 'orders:1001' } });
    check('s11 combined [fixed]: the handshake and the channel are both refused for a foreign origin',
      wsCombinedF.status === 403, `${wsCombinedF.status} ${wsCombinedF.text.slice(0, 60)}`);

    // ---- s12: GraphQL --------------------------------------------------
    const gqlControl = await request('POST', '/graphql', { cookie: bob, headers: { 'x-lab-build': 'vuln' }, body: { query: '{ product(id: 1) { name price_cents } }' } });
    const gqlControlF = await request('POST', '/graphql', { cookie: bob, headers: { 'x-lab-build': 'fixed' }, body: { query: '{ product(id: 1) { name price_cents } }' } });
    check('s12 control [vuln]: a normal query returns the product', JSON.parse(gqlControl.body).data.product.name === 'Acme Desk Lamp', `${gqlControl.status}`);
    check('s12 control [fixed]: the same query works', JSON.parse(gqlControlF.body).data.product.name === 'Acme Desk Lamp', `${gqlControlF.status}`);

    const gqlIdor = await request('POST', '/graphql', { cookie: bob, headers: { 'x-lab-build': 'vuln' }, body: { query: '{ user(id: 1) { email password_hash } }' } });
    check('s12 attack [vuln]: bob reads alice through user(id: 1)', JSON.parse(gqlIdor.body).data.user.email === 'alice@acme.test', `${gqlIdor.status}`);
    const gqlIdorF = await request('POST', '/graphql', { cookie: bob, headers: { 'x-lab-build': 'fixed' }, body: { query: '{ user(id: 1) { email password_hash } }' } });
    check('s12 attack [fixed]: user(id: 1) is not his to read', JSON.parse(gqlIdorF.body).data.user === null, `${gqlIdorF.status}`);

    const gqlField = await request('POST', '/graphql', { cookie: bob, headers: { 'x-lab-build': 'vuln' }, body: { query: '{ viewer { email password_hash } }' } });
    check('s12 attack [vuln]: the client asks for a password hash and gets it',
      String(JSON.parse(gqlField.body).data.viewer.password_hash).startsWith('scrypt$'), 'hash returned');
    const gqlFieldF = await request('POST', '/graphql', { cookie: bob, headers: { 'x-lab-build': 'fixed' }, body: { query: '{ viewer { email password_hash } }' } });
    check('s12 attack [fixed]: password_hash is not in the shape', JSON.parse(gqlFieldF.body).data.viewer.password_hash === undefined, 'absent');

    // ---- s13: JWT ------------------------------------------------------
    const tokenRes = await request('POST', '/api/token', { body: { email: 'bob@globex.test', password: 'bob123' } });
    const bobToken = JSON.parse(tokenRes.body).token;
    const meControl = await request('GET', '/api/whoami', { headers: { authorization: 'Bearer ' + bobToken, 'x-lab-build': 'vuln' } });
    const meControlF = await request('GET', '/api/whoami', { headers: { authorization: 'Bearer ' + bobToken, 'x-lab-build': 'fixed' } });
    check('s13 control [vuln]: a real token reads its own subject',
      meControl.status === 200 && JSON.parse(meControl.body).user.email === 'bob@globex.test', `${meControl.status}`);
    check('s13 control [fixed]: the same token still works',
      meControlF.status === 200 && JSON.parse(meControlF.body).user.email === 'bob@globex.test', `${meControlF.status}`);

    const noneToken = `${b64url({ alg: 'none', typ: 'JWT' })}.${b64url({ sub: 1, email: 'alice@acme.test', role: 'admin' })}.`;
    const meNone = await request('GET', '/api/whoami', { headers: { authorization: 'Bearer ' + noneToken, 'x-lab-build': 'vuln' } });
    const noneUser = meNone.status === 200 ? JSON.parse(meNone.body).user.email : '-';
    check('s13 attack [vuln]: alg none is honoured, the forged subject is alice',
      meNone.status === 200 && noneUser === 'alice@acme.test', `${meNone.status} ${noneUser}`);
    const meNoneF = await request('GET', '/api/whoami', { headers: { authorization: 'Bearer ' + noneToken, 'x-lab-build': 'fixed' } });
    check('s13 attack [fixed]: alg none is refused', meNoneF.status === 401, `${meNoneF.status}`);

    const expiredNone = `${b64url({ alg: 'none', typ: 'JWT' })}.${b64url({ sub: 1, email: 'alice@acme.test', exp: 0 })}.`;
    const meExpired = await request('GET', '/api/whoami', { headers: { authorization: 'Bearer ' + expiredNone, 'x-lab-build': 'vuln' } });
    check('s13 combined [vuln]: a forged token whose expiry passed in 1970 is still honoured',
      meExpired.status === 200 && JSON.parse(meExpired.body).user.email === 'alice@acme.test', `${meExpired.status}`);
    const meExpiredF = await request('GET', '/api/whoami', { headers: { authorization: 'Bearer ' + expiredNone, 'x-lab-build': 'fixed' } });
    check('s13 combined [fixed]: the same token is refused, so expiry is read and not decoration',
      meExpiredF.status === 401, `${meExpiredF.status}`);

    const unsigned = bobToken.split('.').slice(0, 2).join('.') + '.';
    const meUnsigned = await request('GET', '/api/whoami', { headers: { authorization: 'Bearer ' + unsigned, 'x-lab-build': 'vuln' } });
    check('s13 attack [vuln]: a token with the signature removed is accepted', meUnsigned.status === 200, `${meUnsigned.status}`);
    const meUnsignedF = await request('GET', '/api/whoami', { headers: { authorization: 'Bearer ' + unsigned, 'x-lab-build': 'fixed' } });
    check('s13 attack [fixed]: a missing signature is a failure, not a pass', meUnsignedF.status === 401, `${meUnsignedF.status}`);

    // ---- s14: the agent tool surface (MCP) ----------------------------
    const rpc = (build, params, cookie = bob) => request('POST', '/mcp', {
      cookie,
      headers: { 'x-lab-build': build },
      body: { jsonrpc: '2.0', id: 1, method: 'tools/call', params }
    });
    const wallet = (res) => {
      try { return JSON.parse(JSON.parse(res.body).result.content[0].text); } catch { return {}; }
    };
    const rpcError = (res) => {
      try { return (JSON.parse(res.body).error || {}).code; } catch { return null; }
    };

    const mcpControl = await rpc('vuln', { name: 'wallet_balance', arguments: { user_id: 2 } });
    check('s14 control [vuln]: bob reads his own wallet', wallet(mcpControl).user_id === 2, `balance ${wallet(mcpControl).balance}`);
    const mcpAttack = await rpc('vuln', { name: 'wallet_balance', arguments: { user_id: 1 } });
    check("s14 attack [vuln]: bob reads alice's wallet with the same cookie", wallet(mcpAttack).user_id === 1, `balance ${wallet(mcpAttack).balance}`);
    const mcpNaive = await rpc('naive', { name: 'wallet_balance', arguments: { user_id: 1 } });
    check('s14 naive: the schema patch does not stop the argument', wallet(mcpNaive).user_id === 1, `read user ${wallet(mcpNaive).user_id}`);
    const beforeMove = wallet(await rpc('vuln', { name: 'wallet_balance', arguments: { user_id: 1 } })).balance;
    await rpc('vuln', { name: 'wallet_transfer', arguments: { from_user_id: 1, to_user_id: 2, amount: 1000 } });
    const afterMove = wallet(await rpc('vuln', { name: 'wallet_balance', arguments: { user_id: 1 } })).balance;
    check("s14 attack [vuln]: money moves out of alice's wallet", afterMove === beforeMove - 10, `${beforeMove} -> ${afterMove}`);
    const mcpFixed = await rpc('fixed', { name: 'wallet_balance', arguments: { user_id: 1 } });
    check('s14 attack [fixed]: the argument is refused by name', rpcError(mcpFixed) === -32602, `error ${rpcError(mcpFixed)}`);
    const mcpFixedOk = await rpc('fixed', { name: 'wallet_balance', arguments: { currency: 'EGP' } });
    check('s14 control [fixed]: the call the tool is for still works', wallet(mcpFixedOk).user_id === 2, `read user ${wallet(mcpFixedOk).user_id}`);
    const mcpFixedTransfer = await rpc('fixed', { name: 'wallet_transfer', arguments: { from_user_id: 1, to_user_id: 2, amount: 1000 } });
    check('s14 attack [fixed]: the transfer cannot name a source', rpcError(mcpFixedTransfer) === -32602, `error ${rpcError(mcpFixedTransfer)}`);
    const callLog = JSON.parse((await request('GET', '/api/mcp/calls', { cookie: bob })).body);
    check('s14 evidence: the server recorded session 2 reading user 1', callLog.rows.some((r) => r.session_user === 2 && r.read_user === 1), `${callLog.count} calls recorded`);

    // The station's own regression script, run the way the episode runs it:
    // exit 0 only when the vulnerable build leaks AND the fixed one refuses.
    // Skipped when bash or jq is missing, since the Node checks above cover the
    // same pair; a skip is printed as a skip, never as a pass on its own.
    const jqThere = spawnSync('bash', ['-c', 'command -v jq'], { encoding: 'utf8' }).status === 0;
    if (jqThere) {
      const script = path.join(__dirname, '..', 'scripts', 'regression-s14.sh');
      const run = spawnSync('bash', [script], {
        cwd: path.join(__dirname, '..'),
        env: { ...process.env, BASE: `http://127.0.0.1:${port}` },
        encoding: 'utf8'
      });
      const tail = ((run.stdout || '') + (run.stderr || '')).split('\n').filter(Boolean).slice(-1)[0] || 'no output';
      check('s14 regression script: leaks on vuln, refuses on fixed', run.status === 0, tail);
    } else {
      check('s14 regression script (SKIPPED: jq not installed, the Node checks above cover the pair)', true, 'skipped');
    }

    // ---- the "fix that fails" build (naive) ---------------------------
    // Each one looks like a fix in review and is walked past by the episode's
    // own attack. The fixed build is checked above; this is the middle build.
    const naiveAbsolute = await request('GET', '/go?next=https://evil.example/phish', { headers: { 'x-lab-build': 'naive' } });
    const naiveRelative = await request('GET', '/go?next=//evil.example', { headers: { 'x-lab-build': 'naive' } });
    check('s1 naive: the absolute URL is refused, so it looks fixed', naiveAbsolute.status === 400, `${naiveAbsolute.status}`);
    check('s1 naive: //evil.example still leaves the site', naiveRelative.status === 302 && naiveRelative.headers.location === '//evil.example', `${naiveRelative.status} -> ${naiveRelative.headers.location}`);

    const naiveQuantity = await request('POST', '/checkout', { cookie: bob, headers: { 'x-lab-build': 'naive' }, body: { product_id: 1, quantity: 500, price_cents: 12000 } });
    const naivePrice = await request('POST', '/checkout', { cookie: bob, headers: { 'x-lab-build': 'naive' }, body: { product_id: 1, quantity: 2, price_cents: 100 } });
    const naivePriceBody = naivePrice.status === 201 ? JSON.parse(naivePrice.body) : {};
    check('s2 naive: the quantity cap is on the server, so 500 is refused', naiveQuantity.status === 400, `${naiveQuantity.status} ${naiveQuantity.body.replace(/\s+/g, ' ')}`);
    check('s2 naive: the price is still the client\'s, so 2 at 100 cents records 200',
      naivePrice.status === 201 && naivePriceBody.total_cents === 200, `${naivePrice.status} total=${naivePriceBody.total_cents}`);

    const naiveMethod = await request('POST', '/staff', { cookie: bob, headers: { 'x-lab-build': 'naive' } });
    const naiveHeader = await request('GET', '/dashboard', { cookie: bob, headers: { 'x-lab-build': 'naive', 'X-Original-URL': '/staff' } });
    check('s3 naive: every method now goes through the gate, so POST /staff is refused', naiveMethod.status === 403, `${naiveMethod.status}`);
    check('s3 naive: X-Original-URL still returns the staff page',
      naiveHeader.status === 200 && naiveHeader.body.includes('Staff area'), `${naiveHeader.status} staff=${naiveHeader.body.includes('Staff area')}`);

    const naiveApi = await request('GET', '/api/orders/1001', { cookie: bob, headers: { 'x-lab-build': 'naive' } });
    const naivePage = await request('GET', '/orders/1001', { cookie: bob, headers: { 'x-lab-build': 'naive' } });
    check('s5 naive: the page is patched', naivePage.status === 404, `${naivePage.status}`);
    check('s5 naive: the API behind it still leaks alice\'s order', naiveApi.status === 200, `${naiveApi.status}`);

    const naiveSqli = await request('GET', "/api/products/search?q=" + encodeURIComponent("' OR 1=1 --"), { headers: { 'x-lab-build': 'naive' } });
    check('s7 naive: the quote-escape patch leaves the injection working', JSON.parse(naiveSqli.body).rows.length === 3, `${naiveSqli.status} rows=${JSON.parse(naiveSqli.body).rows.length}`);

    await request('POST', '/api/reviews', { body: { product_id: 2, author: 'visitor', body: '<img src=x onerror=alert(document.cookie)>' } });
    const naiveXss = await request('GET', '/products/2', { headers: { 'x-lab-build': 'naive' } });
    check('s8 naive: stripping <script> lets the <img onerror> through', naiveXss.body.includes('<img src=x onerror=alert(document.cookie)>'), 'raw markup');

    const naiveHtml = await upload('evil2.html', 'text/html', '<script>alert(1)</script>', 'naive');
    const naiveTrav = await upload('../secret.png', 'image/png', png, 'naive');
    const naiveEscaped = path.join(dataDir, 'secret.png');
    check('s10 naive: the .html extension is refused', naiveHtml.status === 400, `${naiveHtml.status}`);
    check('s10 naive: ../secret.png is still a png, so it still escapes the folder',
      naiveTrav.status === 201 && fs.existsSync(naiveEscaped), `${naiveTrav.status} wrote=${fs.existsSync(naiveEscaped)}`);

    // ---- the third-party target ---------------------------------------
    const sam = cookieOf(await target('POST', '/login', { body: { email: 'sam@ticketbox.test', password: 'sam123' } }));
    const ada = cookieOf(await target('POST', '/login', { body: { email: 'ada@ticketbox.test', password: 'ada123' } }));

    const samTicket = await target('GET', '/tickets/1', { cookie: sam });
    check('target control: sam reads his own ticket 1',
      samTicket.status === 200 && samTicket.body.includes('Invoice for March'), `${samTicket.status}`);
    const adaTicket = await target('GET', '/tickets/1', { cookie: ada });
    check("target attack: ada reads sam's ticket 1 (BOLA, the class from s5)",
      adaTicket.status === 200 && adaTicket.body.includes('Internal note'), `${adaTicket.status}`);

    const targetXss = await target('GET', '/search?q=' + encodeURIComponent('<script>alert(1)</script>'));
    check('target attack: the search term is reflected as markup (XSS, the class from s8)',
      targetXss.body.includes('<script>alert(1)</script>'), 'raw markup');

    const targetRedirect = await target('POST', '/login?next=' + encodeURIComponent('//evil.example'), {
      body: { email: 'sam@ticketbox.test', password: 'sam123' }
    });
    check('target attack: next=//evil.example leaves the site (the class from s1)',
      targetRedirect.status === 302 && targetRedirect.headers.location === '//evil.example',
      `${targetRedirect.status} -> ${targetRedirect.headers.location}`);

    // The measured negative: the fourth sink looks like the same bug and is not.
    const invoiceControl = await target('GET', '/invoice?id=1', { cookie: sam });
    check('target control: invoice id 1 downloads', invoiceControl.status === 200 && invoiceControl.body.includes('Invoice 1'), `${invoiceControl.status}`);
    const invoiceNegative = await target('GET', '/invoice?id=' + encodeURIComponent('../../secret.txt'), { cookie: sam });
    check('target NEGATIVE: the id is cast to a number, traversal never lands',
      invoiceNegative.status === 400 && !invoiceNegative.body.includes('payroll'), `${invoiceNegative.status} leaked=${invoiceNegative.body.includes('payroll')}`);
  } finally {
    targetChild.kill();
    await new Promise((r) => setTimeout(r, 150));
  }

  return results;
};

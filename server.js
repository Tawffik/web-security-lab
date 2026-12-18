// server.js — the whole server. Start it with: node server.js
//
// What happens to one request, in order, and nothing else:
//   1. read the URL, the cookies, the body
//   2. find the session (if any)
//   3. hand the request to the first route that matches
// Every feature registers its own routes from src/features/<station>.js.
const http = require('node:http');
const path = require('node:path');
const fs = require('node:fs');

const { open } = require('./src/db');
const { createLab, FEATURES } = require('./src/lab');
const { createRouter } = require('./src/router');
const { parseCookies, cookie, readBody, readRawBody, newSessionId, escapeHtml } = require('./src/util');
const { send, json, text, html, redirect, page } = require('./src/http');
const mitigations = require('./src/mitigations');

const PORT = Number(process.env.PORT || 3000);
const HOST = process.env.LAB_HOST || '127.0.0.1';
const DATA_DIR = process.env.DATA_DIR || path.join(__dirname, 'data', 'default');
const PUBLIC_DIR = path.join(__dirname, 'public');

const db = open(DATA_DIR);
const lab = createLab();

// Sessions live in memory: restarting the server logs everyone out. That is fine
// for a lab and it keeps the state visible. sessions: id -> { userId, authenticated, mfaPending }
const sessions = new Map();
// The fake inbox. Reset links and OTP codes are "delivered" here instead of by email,
// because this lab has no external accounts and nothing leaves the machine.
const outbox = [];
// Remember-me tokens: token -> userId. A remember token is a second credential that lives
// for 30 days, and the question station 4 asks with it is whether signing out revokes it.
// Until 2026-12-18 the lab had no remember-me surface at all, so the row that asks that
// question had nothing to run against.
const rememberTokens = new Map();

const router = createRouter();

// ---------------------------------------------------------------- core routes

router.get('/', (ctx) => {
  html(ctx.res, 200, page('Home', `
    <h1>One app, fourteen features, two or three builds each</h1>
    <p>This is a shop. It grows one feature per episode, and every feature ships at least twice:
       a vulnerable build and a fixed build. You choose which one answers.</p>
    <p>Sign in as one of the two seeded users, then open <a href="/lab">the lab panel</a>.</p>
    <ul>
      <li><code>alice@acme.test</code> / <code>alice123</code> — tenant acme, role admin, owns order 1001</li>
      <li><code>bob@globex.test</code> / <code>bob123</code> — tenant globex, role user, owns order 2001</li>
      <li><code>carol@acme.test</code> / <code>carol123</code> — tenant acme, role user, no MFA: a login that completes in one request</li>
    </ul>
    <p>Nothing here talks to the internet. No accounts, no keys, no analytics.</p>`, ctx.user));
});

router.get('/style.css', (ctx) => {
  const css = fs.readFileSync(path.join(PUBLIC_DIR, 'style.css'));
  send(ctx.res, 200, css, { 'Content-Type': 'text/css; charset=utf-8' });
});

router.get('/app.js', (ctx) => {
  const js = fs.readFileSync(path.join(PUBLIC_DIR, 'app.js'));
  send(ctx.res, 200, js, { 'Content-Type': 'application/javascript; charset=utf-8' });
});

router.get('/lab', (ctx) => {
  const rows = FEATURES.map((f) => {
    const mode = lab.saved(f.id);
    const naiveButton = lab.hasNaive(f.id)
      ? `<form method="post" action="/lab/mode" class="inline">
           <input type="hidden" name="id" value="${f.id}">
           <input type="hidden" name="mode" value="naive"><button ${mode === 'naive' ? 'disabled' : ''}>naive</button>
         </form>`
      : '<span class="muted" title="no in-between build for this station">—</span>';
    return `<tr>
      <td><code>${f.id}</code></td>
      <td>${escapeHtml(f.name)}<br><small>${escapeHtml(f.attack)}</small></td>
      <td class="${mode}">${mode}</td>
      <td>
        <form method="post" action="/lab/mode" class="inline">
          <input type="hidden" name="id" value="${f.id}">
          <input type="hidden" name="mode" value="vuln"><button ${mode === 'vuln' ? 'disabled' : ''}>vulnerable</button>
        </form>
        ${naiveButton}
        <form method="post" action="/lab/mode" class="inline">
          <input type="hidden" name="id" value="${f.id}">
          <input type="hidden" name="mode" value="fixed"><button ${mode === 'fixed' ? 'disabled' : ''}>fixed</button>
        </form>
      </td>
      <td><a href="/tasks/${f.id}">task</a></td>
    </tr>`;
  }).join('');

  html(ctx.res, 200, page('Lab panel', `
    <h1>Lab panel</h1>
    <p>Each feature answers as <strong>vulnerable</strong>, <strong>naive</strong> or <strong>fixed</strong>. Flip one, rerun the same
       request, and the only thing that changed is the check.</p>
    <p><strong>naive</strong> is the patch a competent developer writes first: it looks like a fix, the episode's
       attack walks straight past it, and only the fixed build holds. It exists on s1, s2, s3, s5, s7, s8, s10 and s14;
       on the others the dash means there is nothing in between.</p>
    ${lab.forced ? `<p class="warn">LAB_MODE=${lab.forced} is set in the environment, so it overrides this panel.
       Start with <code>npm start</code> to use the saved settings.</p>` : ''}
    <table><thead><tr><th>#</th><th>Feature</th><th>Build</th><th>Switch</th><th></th></tr></thead>
    <tbody>${rows}</tbody></table>
    <p>Two more ways to flip a build: the header <code>x-lab-build: vuln|naive|fixed</code> on one request, or
       <code>npm run vuln</code> / <code>npm run fixed</code> for two servers side by side (ports 3000 and 3001).</p>
    <p><a href="/lab/outbox">Fake inbox</a> — reset links and OTP codes land here instead of in email.</p>
    <form method="post" action="/lab/reset"><button>Set every build back to vulnerable</button></form>`, ctx.user));
});

router.post('/lab/mode', async (ctx) => {
  lab.set(ctx.body.id, ctx.body.mode);
  redirect(ctx.res, 303, '/lab');
});

router.post('/lab/reset', (ctx) => {
  lab.setAll('vuln');
  redirect(ctx.res, 303, '/lab');
});

// Which build answers for a station, and whether that build exists at all.
// The frame prints the build, so the build has to be real: this is the endpoint
// the invariant test asks, and the one a lane can curl before it films a label.
router.get('/lab/build/:id', (ctx) => {
  const id = String(ctx.params.id);
  try {
    const mode = lab.mode(id, ctx.req);
    return json(ctx.res, 200, { station: id, mode, has_naive: lab.hasNaive(id) });
  } catch (err) {
    return json(ctx.res, 400, { station: id, error: err.message });
  }
});

router.get('/lab/outbox', (ctx) => {
  const items = outbox.slice().reverse().map((m) => `
    <article><h3>${escapeHtml(m.subject)}</h3><p>to ${escapeHtml(m.to)}</p><pre>${escapeHtml(m.body)}</pre></article>`).join('')
    || '<p>Empty. Ask for a password reset and it appears here.</p>';
  html(ctx.res, 200, page('Fake inbox', `<h1>Fake inbox</h1>
    <p>This stands in for the user's email. In a real system these codes would be secret;
       here they are visible so the lab needs no mail account.</p>${items}`, ctx.user));
});

// Task pages: the assignment the viewer gets for each feature.
router.get('/tasks/:id', (ctx) => {
  const file = path.join(__dirname, 'tasks', `${ctx.params.id}.md`);
  if (!fs.existsSync(file)) return text(ctx.res, 404, 'No task for ' + ctx.params.id);
  html(ctx.res, 200, page('Task ' + ctx.params.id,
    `<p><a href="/lab">back to the lab panel</a></p><pre class="doc">${escapeHtml(fs.readFileSync(file, 'utf8'))}</pre>`, ctx.user));
});

// ---------------------------------------------------------------- request cycle

function sessionFor(req) {
  const cookies = parseCookies(req.headers.cookie);
  const sid = cookies.sid;
  const live = sid ? sessions.get(sid) : null;
  if (live) return { sid, session: live, remembered: false };
  // No live session, but a remember token: the app signs the holder back in. Whether the
  // token still exists after a sign-out is the whole of the row this surface is for.
  const rmb = cookies.rmb;
  const userId = rmb ? rememberTokens.get(rmb) : null;
  if (userId) {
    const fresh = newSessionId();
    sessions.set(fresh, { userId, authenticated: true, mfaPending: false, remembered: true });
    return { sid: fresh, session: sessions.get(fresh), remembered: true };
  }
  return { sid: sid || null, session: null, remembered: false };
}

// The session cookie. Station 4 owns its flags: the vulnerable build leaves
// HttpOnly off, so any script on the page can read the session id.
function startSession(res, req, userId, extra = {}) {
  const sid = newSessionId();
  const httpOnly = lab.mode('s4', req) === 'fixed';
  sessions.set(sid, { userId, authenticated: true, mfaPending: false, ...extra });
  const cookies = [cookie('sid', sid, { httpOnly, sameSite: 'Lax', maxAge: 3600 })];
  if (extra.remember) {
    const token = newSessionId() + newSessionId();
    rememberTokens.set(token, userId);
    cookies.push(cookie('rmb', token, { httpOnly: true, sameSite: 'Lax', maxAge: 30 * 24 * 3600 }));
  }
  res.setHeader('Set-Cookie', cookies.length === 1 ? cookies[0] : cookies);
  return sid;
}

function endSession(res, sid) {
  if (sid) sessions.delete(sid);
  res.setHeader('Set-Cookie', cookie('sid', '', { maxAge: 0 }));
}

// The context object every handler receives. One place to look for what a
// handler can see: the request, the session, the database, the lab, and the
// two helpers that write a response.
function buildContext(req, res, body, raw) {
  const url = new URL(req.url, `http://${req.headers.host || 'localhost'}`);
  const { sid, session } = sessionFor(req);
  // A session that still owes its second factor is not an identity yet. The
  // fixed build resolves no user for it, so every handler that asks "who is
  // this" gets nothing wherever it asks, instead of each route remembering to
  // check the flag. The vulnerable build hands the identity out anyway.
  const owesFactor = Boolean(session && session.mfaPending && !session.authenticated);
  // The naive patch fixes the page and leaves the resolution alone: the page sends
  // a pending session to the code, and every other route still gets an identity.
  const pendingIsIdentity = owesFactor && lab.quiet('s4', req) !== 'fixed';
  const row = session
    ? db.prepare('SELECT id, tenant_id, email, role FROM users WHERE id = ?').get(session.userId) || null
    : null;
  const user = session && (!owesFactor || pendingIsIdentity) ? row : null;
  return {
    req, res, url,
    method: req.method,
    path: url.pathname,
    query: url.searchParams,
    body: body || {},
    raw: raw || null,          // the bytes, for multipart uploads (station 10)
    sid, session, user,
    remembered: Boolean(session && session.remembered),
    rememberTokens,
    pendingFactor: owesFactor,   // true while the session owes its second factor
    pendingUser: owesFactor ? row : null,  // who it will be, once it has paid
    db, lab, outbox, sessions,
    startSession: (userId, extra) => startSession(res, req, userId, extra),
    endSession: () => endSession(res, sid)
  };
}

const server = http.createServer(async (req, res) => {
  let body = {};
  let raw = null;
  const contentType = String(req.headers['content-type'] || '');
  try {
    if (contentType.startsWith('multipart/form-data')) {
      // An upload is bytes. Parsing it as text would corrupt the file, so it
      // goes down its own path and station 10 does the parsing.
      raw = await readRawBody(req);
    } else if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(req.method)) {
      body = await readBody(req);
    }
  } catch (err) {
    return text(res, 400, 'Could not read the body: ' + err.message);
  }

  const ctx = buildContext(req, res, body, raw);

  // A build a station does not have is refused here, before any handler runs:
  // the label goes on the frame, so a label with no build behind it is an error
  // the request sees rather than a word printed over a vuln take.
  // Station 9: the vulnerable build announces itself on every response. This
  // read is about s9, not about the station this request is for, so it asks
  // quietly: a header aimed at another station must not be refused here.
  if (lab.quiet('s9', req) !== 'fixed') res.setHeader('X-Powered-By', 'Nileshop/1.2.3 (node)');

  // Station 3's second half lives here: this build trusts a header that says
  // which URL the front controller should route on. The naive patch never
  // touched the routing, only the gate, so it routes on the header too.
  let routePath = ctx.path;
  if (lab.mode('s3', req) !== 'fixed' && req.headers['x-original-url']) {
    routePath = String(req.headers['x-original-url']);
  }

  // The mitigation layer runs before anything else, the way an edge control
  // would. It is empty unless a pipeline run has put a rule in mitigations.json.
  const mitigation = mitigations.check(ctx);
  if (mitigation) {
    res.setHeader('X-Mitigation', mitigation.rule.id);
    if (ctx.path.startsWith('/api/')) {
      return json(res, mitigation.status, { error: mitigation.message, mitigation: mitigation.rule.id });
    }
    return text(res, mitigation.status, mitigation.message + ' (' + mitigation.rule.id + ')');
  }

  // Station 3's gate runs here, before any route is chosen, the way a front
  // controller would. It is given the same path the router will use.
  const gate = require('./src/features/s3').gate(ctx, routePath, lab.quiet('s3', req));
  if (gate === 'deny') {
    return text(res, 403, 'Forbidden: the staff area is for admins.');
  }
  if (gate === 'login') {
    return redirect(res, 303, '/login?next=' + encodeURIComponent(ctx.path));
  }

  const found = router.match(req.method, routePath) || router.match(req.method, ctx.path);
  if (!found) {
    if (ctx.path.startsWith('/api/')) return json(res, 404, { error: 'no such endpoint' });
    return html(res, 404, page('Not found', `<h1>404</h1><p>No route for ${escapeHtml(ctx.method)} ${escapeHtml(ctx.path)}</p>`, ctx.user));
  }

  try {
    // Params from the pattern ('/orders/:id') are on the context, so a handler
    // reads them the same way it reads the query string.
    ctx.params = found.params;
    await found.handler(ctx);
  } catch (err) {
    if (err && err.name === 'NoSuchBuild') {
      return json(res, 400, { error: err.message });
    }
    // Station 9: the vulnerable build prints the error and the stack to the client.
    // The fixed build logs it and says nothing.
    console.error('[error]', err);
    if (lab.mode('s9', req) === 'fixed') {
      return text(res, 500, 'Internal error');
    }
    return text(res, 500, 'Internal error: ' + err.message + '\n' + err.stack);
  }
});

// Every feature adds its routes to the same router, in station order.
for (const feature of ['s1', 's2', 's3', 's4', 's5', 's6', 's7', 's8', 's9', 's10', 's11', 's12', 's13', 's14', 's15', 's16', 's17']) {
  require(`./src/features/${feature}`)(router, { db, lab, outbox, sessions });
}

// Station 11 needs the raw socket, which only arrives on an upgrade event.
server.on('upgrade', (req, socket, head) => {
  const { handleUpgrade } = require('./src/features/s11');
  try {
    handleUpgrade(req, socket, head, { db, lab, sessions });
  } catch (err) {
    // An upgrade has no router behind it, so an error here would otherwise take
    // the process down. Answer the request and close the socket.
    socket.write('HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n' + (err && err.message ? err.message : 'bad request') + '\n');
    socket.destroy();
  }
});

server.listen(PORT, HOST, () => {
  console.log(`Security lab on http://localhost:${PORT}`);
  console.log(`  data: ${DATA_DIR}`);
  console.log(`  LAB_MODE: ${lab.forced || '(not set — the /lab panel decides)'}`);
  console.log('  users: alice@acme.test / alice123  ·  bob@globex.test / bob123');
});

module.exports = { server, db, lab, sessions, outbox };

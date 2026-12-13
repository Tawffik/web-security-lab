// Station 9 — Hunting workflow.
//
// This station is not a new vulnerability. It is the workflow: recon, then a
// request, then a proof pair, then a report. What it adds to the app is the
// surface a hunter actually meets first, and one deliberate information leak
// to find in the recon step.
//
// THE MISSING CHECK (vulnerable build): the app tells strangers what it runs and
// where its private parts are. robots.txt names the internal endpoints, the
// backup endpoint hands out the user table, and error pages print stack traces.
// The fixed build says nothing it was not asked.
const fs = require('node:fs');
const path = require('node:path');
const { json, text, html, page } = require('../http');
const { escapeHtml } = require('../util');

const CHECKLIST = [
  'Read the flow: which input reaches which sink?',
  'Find the input you control (query, body, header, cookie, path).',
  'Name the trust boundary it crosses.',
  'Send the request. Keep the raw request and the raw response.',
  'Run the control: the same request that must succeed, on your own object.',
  'Run the attack: the same request with the other user\'s object.',
  'Record status, body, and what changed on the server.',
  'Write the fix as a diff, not as advice.'
];

module.exports = function register(router, { db, lab }) {
  router.get('/robots.txt', (ctx) => {
    if (lab.mode('s9', ctx.req) !== 'vuln') {
      // Both patched builds empty the map. The naive patch stops there, which is
      // the first thing anyone does and the whole of the fix it thinks it wrote.
      return text(ctx.res, 200, 'User-agent: *\nDisallow:\n');
    }
    // VULNERABLE: a map of the private parts, handed to anyone who asks.
    text(ctx.res, 200, [
      'User-agent: *',
      'Disallow: /staff',
      'Disallow: /api/admin/',
      'Disallow: /internal/metadata',
      'Disallow: /backup.sql',
      'Disallow: /api/tenant/'
    ].join('\n') + '\n');
  });

  router.get('/backup.sql', (ctx) => {
    if (lab.mode('s9', ctx.req) === 'fixed') return text(ctx.res, 404, 'Not found');
    // VULNERABLE: a "temporary" backup left in the web root.
    const users = db.prepare('SELECT id, tenant_id, email, password_hash, role FROM users').all();
    const lines = ['-- nileshop backup, do not publish', 'CREATE TABLE users (...);'];
    for (const u of users) {
      lines.push(`INSERT INTO users VALUES (${u.id}, ${u.tenant_id}, '${u.email}', '${u.password_hash}', '${u.role}');`);
    }
    text(ctx.res, 200, lines.join('\n') + '\n');
  });

  // The hunting page: the checklist, and the probes in one place.
  router.get('/lab/hunt', (ctx) => {
    html(ctx.res, 200, page('Hunting workflow', `
      <h1>Hunting workflow</h1>
      <ol>${CHECKLIST.map((s) => `<li>${escapeHtml(s)}</li>`).join('')}</ol>
      <h2>Probes this app answers</h2>
      <ul>
        <li><a href="/robots.txt">/robots.txt</a></li>
        <li><a href="/backup.sql">/backup.sql</a></li>
        <li><a href="/api/products/search?q=lamp">/api/products/search?q=lamp</a></li>
        <li><a href="/api/tenant/orders">/api/tenant/orders</a></li>
        <li><a href="/files?name=welcome.txt">/files?name=welcome.txt</a></li>
        <li><a href="/api/import?url=http://127.0.0.1:3000/internal/metadata">/api/import?url=...</a></li>
      </ul>
      <p><a href="/lab/report">Write the report</a></p>`, ctx.user));
  });

  // The report skeleton. It asks for the proof pair, because a finding without
  // a control is a guess.
  router.get('/lab/report', (ctx) => {
    html(ctx.res, 200, page('Report', `
      <h1>Report skeleton</h1>
      <pre class="doc">Title:      [what breaks] in [where]
Endpoint:   METHOD /path
Input:      [the parameter or header you control]
Boundary:   [the check that should have been there]
Control:    [the request that must succeed, on your own object] -> [status, evidence]
Attack:     [the same request with the other object]           -> [status, evidence]
Impact:     [what an attacker gets, in the owner's terms]
Fix:        [the diff, one line]
Residual:   [what this fix does not cover]</pre>`, ctx.user));
  });

  router.get('/api/health', (ctx) => {
    json(ctx.res, 200, { ok: true, uptime: Math.round(process.uptime()) });
  });
};

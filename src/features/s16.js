// s16.js — the origin the browser trusts, and the data it carries.
//
// The class: the app answers a cross-origin request by echoing whatever Origin it was given,
// and allows credentials with it. A page on any site can then read the signed-in user's data,
// because the browser is doing exactly what the app told it to.
//
// vuln   reflect the caller's Origin and allow credentials.
// fixed  answer only the one origin the app is deployed on; anything else gets no CORS header
//        at all, which is what makes the browser refuse to hand the body to the other site.
const ALLOWED_ORIGIN = 'https://app.nileshop.test';

function json(res, status, body, extra) {
  const payload = JSON.stringify(body, null, 2);
  res.writeHead(status, Object.assign({
    'Content-Type': 'application/json; charset=utf-8',
    'Content-Length': Buffer.byteLength(payload)
  }, extra || {}));
  res.end(payload);
}

module.exports = function register(router, { db, lab }) {
  router.get('/api/account', (ctx) => {
    const origin = String(ctx.req.headers.origin || '');
    const mode = lab.mode('s16', ctx.req);

    if (!ctx.user) {
      // No session: nothing to protect, and the headers are still worth reading so the shape of
      // the answer does not change with the caller's identity.
      return json(ctx.res, 401, { error: 'login required' }, origin ? { Vary: 'Origin' } : {});
    }

    const user = db.prepare('SELECT id, tenant_id, email, role FROM users WHERE id = ?').get(ctx.user.id);

    if (mode === 'fixed') {
      if (origin && origin !== ALLOWED_ORIGIN) {
        return json(ctx.res, 200, { user, cors: 'refused' }, { Vary: 'Origin' });
      }
      return json(ctx.res, 200, { user, cors: 'allowed' }, {
        'Access-Control-Allow-Origin': ALLOWED_ORIGIN,
        'Access-Control-Allow-Credentials': 'true',
        Vary: 'Origin'
      });
    }

    // VULNERABLE: whatever origin asked is the origin the answer trusts, with credentials.
    const headers = { Vary: 'Origin' };
    if (origin) {
      headers['Access-Control-Allow-Origin'] = origin;
      headers['Access-Control-Allow-Credentials'] = 'true';
    }
    return json(ctx.res, 200, { user, cors: 'reflected' }, headers);
  });
};

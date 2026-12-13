// Station 13 — JWT.
//
// The feature: a token endpoint for the mobile client. POST /api/token with a
// password returns a signed token; GET /api/me accepts it as a Bearer token.
// A JWT is three base64url parts: header.payload.signature.
//
// THE MISSING CHECKS (vulnerable build):
//   1. "alg": "none" is honoured. The token says it has no signature, and the
//      server believes it.
//   2. A token with no signature part at all is accepted too: a missing
//      signature is treated as "nothing to check" instead of "check failed".
//   3. Nothing is compared in constant time, and exp is issued but never read.
const crypto = require('node:crypto');
const { json } = require('../http');
const { verifyPassword } = require('../util');

// One secret per process, printed nowhere. A restart invalidates every token,
// which is fine for a lab and makes the point that the secret is the whole
// security of an HS256 token.
const SECRET = process.env.JWT_SECRET || crypto.randomBytes(24).toString('hex');
const TTL_SECONDS = 15 * 60;

const b64 = (value) => Buffer.from(typeof value === 'string' ? value : JSON.stringify(value)).toString('base64url');
const unb64 = (value) => JSON.parse(Buffer.from(value, 'base64url').toString('utf8'));

function sign(input) {
  return crypto.createHmac('sha256', SECRET).update(input).digest('base64url');
}

function issue(user) {
  const header = { alg: 'HS256', typ: 'JWT' };
  const payload = { sub: user.id, email: user.email, role: user.role, iat: Math.floor(Date.now() / 1000), exp: Math.floor(Date.now() / 1000) + TTL_SECONDS };
  const body = `${b64(header)}.${b64(payload)}`;
  return `${body}.${sign(body)}`;
}

function verifyVulnerable(token) {
  const [h, p, s] = String(token).split('.');
  if (!h || !p) return null;
  let header;
  let payload;
  try {
    header = unb64(h);
    payload = unb64(p);
  } catch {
    return null;
  }
  // 1. the token chooses its own algorithm
  if (header.alg === 'none') return payload;
  // 2. no signature attached, nothing to compare, so it passes
  if (!s) return payload;
  // 3. plain string comparison, and exp is never read
  return s === sign(`${h}.${p}`) ? payload : null;
}

function verifyNaive(token) {
  const [h, p, s] = String(token).split('.');
  if (!h || !p) return null;
  let header;
  let payload;
  try {
    header = unb64(h);
    payload = unb64(p);
  } catch {
    return null;
  }
  if (header.alg === 'none') return null;
  if (!s) return payload;
  return s === sign(`${h}.${p}`) ? payload : null;
}

function verifyFixed(token) {
  const parts = String(token).split('.');
  if (parts.length !== 3) return null;
  const [h, p, s] = parts;
  let header;
  let payload;
  try {
    header = unb64(h);
    payload = unb64(p);
  } catch {
    return null;
  }
  // The algorithm is the server's choice, not the token's.
  if (header.alg !== 'HS256') return null;
  const expected = Buffer.from(sign(`${h}.${p}`));
  const given = Buffer.from(s);
  if (expected.length !== given.length) return null;
  if (!crypto.timingSafeEqual(expected, given)) return null;
  if (typeof payload.exp !== 'number' || payload.exp < Math.floor(Date.now() / 1000)) return null;
  return payload;
}

module.exports = function register(router, { db, lab }) {
  router.post('/api/token', (ctx) => {
    const user = db.prepare('SELECT * FROM users WHERE email = ?').get(String(ctx.body.email || '').toLowerCase());
    if (!user || !verifyPassword(String(ctx.body.password || ''), user.password_hash)) {
      return json(ctx.res, 401, { error: 'bad credentials' });
    }
    json(ctx.res, 200, { token: issue(user), token_type: 'Bearer', expires_in: TTL_SECONDS });
  });

  // /api/whoami, not /api/me: station 6 already owns the profile endpoint, and
  // two routes with the same path is how a router quietly picks a winner.
  router.get('/api/whoami', (ctx) => {
    const header = String(ctx.req.headers.authorization || '');
    if (!header.startsWith('Bearer ')) return json(ctx.res, 401, { error: 'Bearer token required' });
    const token = header.slice(7);
    const mode = lab.mode('s13', ctx.req);
    const claims = mode === 'fixed' ? verifyFixed(token)
      : mode === 'naive' ? verifyNaive(token)
      : verifyVulnerable(token);
    if (!claims) return json(ctx.res, 401, { error: 'invalid token' });
    const user = db.prepare('SELECT id, tenant_id, email, role FROM users WHERE id = ?').get(claims.sub);
    if (!user) return json(ctx.res, 401, { error: 'no such subject' });
    json(ctx.res, 200, { claims, user, build: mode });
  });
};

module.exports.issue = issue;
module.exports.verifyVulnerable = verifyVulnerable;
module.exports.verifyNaive = verifyNaive;
module.exports.verifyFixed = verifyFixed;

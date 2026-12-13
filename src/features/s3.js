// Station 3 — HTTP and routing.
//
// The feature: a staff area, and a product page that is cached because it is
// the same for everybody.
//
// THE MISSING CHECKS (vulnerable build):
//   1. The gate reads the raw URL string and only protects GET. The router
//      reads a different thing (an X-Original-URL header, if present). Two
//      parsers, one request, two different answers about what was asked for.
//   2. The cache is keyed by path alone, and the page it caches is built from
//      the Host header. One request with X-Forwarded-Host puts the attacker's
//      host into a page that is then served to everyone.
//
// naive: the gate is fixed for the method and not for the path. It checks the
// role on every method, so POST /staff is refused, and it still reads ctx.path
// while the router routes on routePath, so the X-Original-URL request still
// returns the staff page. The cache half is untouched: this patch only ever
// looked at the gate.
const { html, page } = require('../http');
const { escapeHtml } = require('../util');

// The gate. server.js calls it before routing, exactly like a front controller.
// `routePath` is the path the router is about to use, which is the only thing
// a gate may reason about.
function gate(ctx, routePath, mode) {
  if (mode === 'fixed') {
    // Fixed: decide on the same path the router will use, for every method,
    // and deny unless the role check passes.
    if (!routePath.startsWith('/staff')) return 'allow';
    if (!ctx.user) return 'login';
    if (ctx.user.role !== 'admin') return 'deny';
    return 'allow';
  }
  if (mode === 'naive') {
    // THE FIX THAT FAILS: the role is checked for every method, not just GET.
    // The path is still ctx.path, the raw URL that arrived, while the router
    // routes on routePath. POST /staff is now refused; the header request is
    // not, because the gate is still reading the wrong value.
    if (!ctx.path.startsWith('/staff')) return 'allow';
    if (!ctx.user || ctx.user.role !== 'admin') return 'deny';
    return 'allow';
  }
  // VULNERABLE: string check on the URL that arrived, and only for GET.
  if (!ctx.path.startsWith('/staff')) return 'allow';
  if (ctx.method !== 'GET') return 'allow';
  if (!ctx.user || ctx.user.role !== 'admin') return 'deny';
  return 'allow';
}

module.exports = function register(router, { lab, db }) {
  // The staff page. Registered for GET and POST because the form posts to itself.
  const staffPage = (ctx) => html(ctx.res, 200, page('Staff area', `
    <h1>Staff area</h1>
    <p>You are ${escapeHtml(ctx.user ? ctx.user.email : 'nobody')}, role
       ${escapeHtml(ctx.user ? ctx.user.role : 'none')}.</p>
    <p>Support queue: 3 open tickets. Tenant keys rotate on the 1st.</p>
    <form method="post" action="/staff"><button>Take the next ticket</button></form>`, ctx.user));
  router.get('/staff', staffPage);
  router.post('/staff', staffPage);

  // ---------------------------------------------------------------- the cache

  const cache = new Map();   // key -> html body. Lives in memory, dies on restart.

  router.get('/products', (ctx) => {
    const mode = lab.mode('s3', ctx.req);
    // Which host ends up in the page, and what the cache is keyed by.
    const host = mode === 'fixed'
      ? null                                                        // fixed: no host in the page at all
      : (ctx.req.headers['x-forwarded-host'] || ctx.req.headers.host || 'localhost');
    const key = mode === 'fixed' ? `${ctx.req.headers.host}${ctx.path}` : ctx.path;

    if (cache.has(key)) {
      return html(ctx.res, 200, cache.get(key), { 'X-Cache': 'HIT' });
    }

    const products = db.prepare('SELECT id, name, price_cents FROM products ORDER BY id').all();
    const items = products.map((p) => `<li>${escapeHtml(p.name)} — ${(p.price_cents / 100).toFixed(2)}
      ${host ? `<a href="http://${escapeHtml(host)}/checkout">buy</a>` : '<a href="/checkout">buy</a>'}</li>`).join('');
    const body = page('Products', `<h1>Products</h1><ul>${items}</ul>`, ctx.user);
    cache.set(key, body);
    html(ctx.res, 200, body, { 'X-Cache': 'MISS', Vary: 'Host' });
  });

  router.post('/lab/cache/clear', (ctx) => {
    cache.clear();
    html(ctx.res, 200, page('Cache', '<h1>Cache cleared</h1><p><a href="/products">Back</a></p>', ctx.user));
  });
};

module.exports.gate = gate;

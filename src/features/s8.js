// Station 8 — Client-side and JavaScript security.
//
// The data comes back and the browser believes it.
//
// THE MISSING CHECKS (vulnerable build):
//   1. A review is stored exactly as typed and rendered with innerHTML, so any
//      markup in it runs. That is stored XSS: one visitor's text runs in the
//      browser of the next visitor, with that visitor's session.
//   2. Settings are merged with a recursive copy that walks into __proto__, so
//      one JSON body can change the prototype of every object in the process.
const { json, html, page } = require('../http');
const { escapeHtml } = require('../util');

const settingsByUser = new Map();

// A recursive merge. It looks harmless and it is the whole bug: it copies
// whatever key it is given, including __proto__.
function mergeVulnerable(target, source) {
  for (const key of Object.keys(source)) {
    if (source[key] && typeof source[key] === 'object') {
      target[key] = target[key] || {};
      mergeVulnerable(target[key], source[key]);
    } else {
      target[key] = source[key];
    }
  }
  return target;
}

module.exports = function register(router, { db, lab }) {
  // ---- stored XSS ---------------------------------------------------------
  router.get('/products/:id', (ctx) => {
    const product = db.prepare('SELECT id, name, price_cents FROM products WHERE id = ?').get(ctx.params.id);
    if (!product) return html(ctx.res, 404, page('Not found', '<h1>404</h1>', ctx.user));
    const reviews = db.prepare('SELECT author, body FROM reviews WHERE product_id = ? ORDER BY id').all(product.id);

    const mode = lab.mode('s8', ctx.req);
    if (mode === 'naive') {
      // THE FIX THAT FAILS: strip <script> tags on the way out. Every payload
      // that does not need a script tag walks past it, and an <img onerror>
      // does not need one.
      const stripped = reviews.map((r) => `<li><strong>${r.author}</strong>: ${String(r.body).replace(/<script/gi, '')}</li>`).join('');
      return html(ctx.res, 200, page(product.name, `
        <h1>${escapeHtml(product.name)}</h1>
        <p>${(product.price_cents / 100).toFixed(2)}</p>
        <h2>Reviews</h2>
        <ul id="reviews">${stripped || '<li>No reviews yet.</li>'}</ul>`, ctx.user));
    }

    const rendered = mode === 'fixed'
      // Fixed: text is text. escapeHtml turns < into &lt;, so the browser shows
      // the characters instead of running them.
      ? reviews.map((r) => `<li><strong>${escapeHtml(r.author)}</strong>: ${escapeHtml(r.body)}</li>`).join('')
      // VULNERABLE: the stored body is placed in the page as markup.
      : reviews.map((r) => `<li><strong>${r.author}</strong>: ${r.body}</li>`).join('');

    html(ctx.res, 200, page(product.name, `
      <h1>${escapeHtml(product.name)}</h1>
      <p>${(product.price_cents / 100).toFixed(2)}</p>
      <h2>Reviews</h2>
      <ul id="reviews">${rendered || '<li>No reviews yet.</li>'}</ul>
      <form method="post" action="/api/reviews">
        <input type="hidden" name="product_id" value="${product.id}">
        <label>Your name <input name="author" value="visitor"></label>
        <label>Review <textarea name="body" rows="3"></textarea></label>
        <button>Post review</button>
      </form>
      <p><small>The form posts JSON with fetch() from public/app.js, the same as a real shop.</small></p>`, ctx.user));
  });

  router.post('/api/reviews', (ctx) => {
    const productId = Number(ctx.body.product_id);
    const product = db.prepare('SELECT id FROM products WHERE id = ?').get(productId);
    if (!product) return json(ctx.res, 400, { error: 'unknown product' });
    // Stored as typed in both builds. The difference is how it is rendered:
    // escaping on output is the fix that survives every storage path.
    db.prepare('INSERT INTO reviews (tenant_id, product_id, author, body) VALUES (?, ?, ?, ?)')
      .run(1, productId, String(ctx.body.author || 'anonymous'), String(ctx.body.body || ''));
    json(ctx.res, 201, { stored: true });
  });

  // ---- prototype pollution ------------------------------------------------
  router.get('/api/settings', (ctx) => {
    if (!ctx.user) return json(ctx.res, 401, { error: 'login required' });
    const settings = settingsByUser.get(ctx.user.id) || { theme: 'light' };
    json(ctx.res, 200, { settings, isAdmin: settings.isAdmin === true });
  });

  router.patch('/api/settings', (ctx) => {
    if (!ctx.user) return json(ctx.res, 401, { error: 'login required' });
    const current = settingsByUser.get(ctx.user.id) || { theme: 'light' };

    if (lab.mode('s8', ctx.req) === 'fixed') {
      // Fixed: a null-prototype object and a fixed list of keys. A body with
      // __proto__ has nothing to reach.
      const next = Object.create(null);
      next.theme = current.theme;
      for (const key of ['theme', 'language', 'density']) {
        if (typeof ctx.body[key] === 'string') next[key] = ctx.body[key];
      }
      settingsByUser.set(ctx.user.id, { ...next });
      return json(ctx.res, 200, { settings: { ...next }, isAdmin: next.isAdmin === true, build: 'fixed' });
    }

    // VULNERABLE: the merge walks into __proto__ and writes there.
    mergeVulnerable(current, ctx.body || {});
    settingsByUser.set(ctx.user.id, current);
    json(ctx.res, 200, { settings: current, build: 'vuln', isAdmin: current.isAdmin === true });
  });
};

module.exports.mergeVulnerable = mergeVulnerable;

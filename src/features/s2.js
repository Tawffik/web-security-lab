// Station 2 — JavaScript and client-side.
//
// The feature: checkout. The page has a form, the form has JavaScript, and the
// JavaScript is strict: quantity between 1 and 5, price shown from the catalog.
//
// THE MISSING CHECK (vulnerable build): the server believes the browser.
// The quantity cap and the price both come from the request body, so anything
// that can post to /checkout (curl, Burp, a five-line script) sets its own
// quantity and its own price. Client-side validation is a courtesy to honest
// users; it is not enforcement, because the client is not yours.
//
// naive: the patch that repeats the quantity rule on the server and leaves the
// price in the body. It passes review because the quantity was the field the
// episode was about, and it fails because the attack was never the quantity.
//
// fixed: the quantity rule again, and the price read from the catalogue, never
// from the request.
const { json, html, page } = require('../http');
const { escapeHtml } = require('../util');

const MAX_QUANTITY = 5;

function product(db, id) {
  return db.prepare('SELECT id, tenant_id, name, price_cents FROM products WHERE id = ?').get(id);
}

module.exports = function register(router, { db, lab }) {
  // The page itself: the same HTML and the same app.js in both builds.
  router.get('/checkout', (ctx) => {
    const products = db.prepare('SELECT id, name, price_cents FROM products ORDER BY id').all();
    const options = products.map((p) => `<option value="${p.id}">${escapeHtml(p.name)} — ${(p.price_cents / 100).toFixed(2)}</option>`).join('');
    html(ctx.res, 200, page('Checkout', `
      <h1>Checkout</h1>
      <p>The browser checks the quantity for you. Watch what the server does when the browser is not the one sending.</p>
      <form method="post" action="/checkout" id="checkout-form">
        <label>Product <select name="product_id">${options}</select></label>
        <label>Quantity <input name="quantity" type="number" value="1" min="1" max="${MAX_QUANTITY}"></label>
        <input type="hidden" name="price_cents" value="12000">
        <p class="total">Total: <span id="total">120.00</span></p>
        <button>Place order</button>
      </form>
      <p><small>Client-side only: <code>public/app.js</code> enforces 1–${MAX_QUANTITY} and fills the price.</small></p>`, ctx.user));
  });

  router.post('/checkout', (ctx) => {
    const productId = Number(ctx.body.product_id);
    const item = product(db, productId);
    if (!item) return json(ctx.res, 400, { error: 'unknown product' });

    const mode = lab.mode('s2', ctx.req);

    if (mode === 'naive') {
      // THE FIX THAT FAILS: the server repeats the quantity rule, and keeps the
      // price the client sent. The quantity abuse is refused, so the patch looks
      // right in review; the price was never the quantity.
      const quantity = Number(ctx.body.quantity);
      if (!Number.isInteger(quantity) || quantity < 1 || quantity > MAX_QUANTITY) {
        return json(ctx.res, 400, { error: `quantity must be a whole number from 1 to ${MAX_QUANTITY}` });
      }
      const price = Number(ctx.body.price_cents);          // <- still attacker-supplied
      const total = price * quantity;
      const info = db.prepare(
        'INSERT INTO orders (tenant_id, user_id, product_id, quantity, total_cents, status, address) VALUES (?, ?, ?, ?, ?, ?, ?)'
      ).run(item.tenant_id, ctx.user ? ctx.user.id : 0, item.id, quantity, total, 'new', String(ctx.body.address || ''));
      return json(ctx.res, 201, {
        order_id: Number(info.lastInsertRowid),
        quantity,
        price_cents_used: price,
        total_cents: total,
        build: 'naive'
      });
    }

    if (mode === 'fixed') {
      // The server repeats the rule the browser was given, and ignores the price
      // the client sent. The catalog is the only source of a price.
      const quantity = Number(ctx.body.quantity);
      if (!Number.isInteger(quantity) || quantity < 1 || quantity > MAX_QUANTITY) {
        return json(ctx.res, 400, { error: `quantity must be a whole number from 1 to ${MAX_QUANTITY}` });
      }
      const total = item.price_cents * quantity;
      const info = db.prepare(
        'INSERT INTO orders (tenant_id, user_id, product_id, quantity, total_cents, status, address) VALUES (?, ?, ?, ?, ?, ?, ?)'
      ).run(item.tenant_id, ctx.user ? ctx.user.id : 0, item.id, quantity, total, 'new', String(ctx.body.address || ''));
      return json(ctx.res, 201, { order_id: Number(info.lastInsertRowid), quantity, total_cents: total, build: 'fixed' });
    }

    // VULNERABLE: quantity and price are taken from the body as sent.
    const quantity = Number(ctx.body.quantity);
    const price = Number(ctx.body.price_cents);          // <- attacker-supplied price
    const total = price * quantity;                       // <- no floor, no ceiling
    const info = db.prepare(
      'INSERT INTO orders (tenant_id, user_id, product_id, quantity, total_cents, status, address) VALUES (?, ?, ?, ?, ?, ?, ?)'
    ).run(item.tenant_id, ctx.user ? ctx.user.id : 0, item.id, quantity, total, 'new', String(ctx.body.address || ''));
    return json(ctx.res, 201, {
      order_id: Number(info.lastInsertRowid),
      quantity,
      price_cents_used: price,
      total_cents: total,
      build: 'vuln'
    });
  });
};

// Station 6 — Business logic. The workflow is the boundary.
//
// The feature: a profile you can edit, a cart quote, and an order status.
// None of these is an injection. Each is a rule the app forgot to state.
//
// THE MISSING CHECKS (vulnerable build):
//   1. PATCH /api/me copies every field of the body into the UPDATE, so the
//      profile form is also a role form. That is mass assignment.
//   2. A quantity of -3 is a number, so the quote adds it up and produces a
//      negative total: the shop now owes the customer money.
//   3. The client may set an order straight to 'shipped', skipping payment.
const { json } = require('../http');

// Fields a user may change about themselves. Anything not listed here is the
// server's to set.
const EDITABLE = ['display_name', 'address'];

module.exports = function register(router, { db, lab }) {
  router.get('/api/me', (ctx) => {
    if (!ctx.user) return json(ctx.res, 401, { error: 'login required' });
    json(ctx.res, 200, { user: db.prepare('SELECT id, tenant_id, email, role FROM users WHERE id = ?').get(ctx.user.id) });
  });

  router.patch('/api/me', (ctx) => {
    if (!ctx.user) return json(ctx.res, 401, { error: 'login required' });

    if (lab.mode('s6', ctx.req) === 'fixed') {
      // Fixed: only the fields on the list are read, so a body carrying "role"
      // is simply ignored. Nothing else about the body can reach the query.
      const body = ctx.body || {};
      const wanted = Object.keys(body).filter((k) => EDITABLE.includes(k));
      if (wanted.length === 0) return json(ctx.res, 400, { error: 'nothing to update', editable: EDITABLE });
      const sets = wanted.map((k) => `${k} = ?`).join(', ');
      db.prepare(`UPDATE users SET ${sets} WHERE id = ?`).run(...wanted.map((k) => body[k]), ctx.user.id);
      return json(ctx.res, 200, { updated: wanted, build: 'fixed' });
    }

    // VULNERABLE: every key in the body becomes a column, including role and
    // tenant_id. The name of the form is not a boundary.
    const body = ctx.body || {};
    const keys = Object.keys(body);
    if (keys.length === 0) return json(ctx.res, 400, { error: 'empty body' });
    const sets = keys.map((k) => `${k} = ?`).join(', ');
    try {
      db.prepare(`UPDATE users SET ${sets} WHERE id = ?`).run(...keys.map((k) => body[k]), ctx.user.id);
    } catch (err) {
      return json(ctx.res, 400, { error: 'update failed: ' + err.message });
    }
    json(ctx.res, 200, { updated: keys, build: 'vuln' });
  });

  // A quote: what this basket would cost.
  router.post('/api/cart/quote', (ctx) => {
    const product = db.prepare('SELECT id, name, price_cents FROM products WHERE id = ?').get(Number(ctx.body.product_id));
    if (!product) return json(ctx.res, 400, { error: 'unknown product' });
    const quantity = Number(ctx.body.quantity);

    const s6mode = lab.mode('s6', ctx.req);
    if (s6mode !== 'vuln') {
      // The rule the shop actually means. A quantity is a count of things, so it
      // is a whole number of at least one. The naive patch adds it to the route
      // that was in the report, which is this one, and to nothing else.
      if (!Number.isInteger(quantity) || quantity < 1) {
        return json(ctx.res, 400, { error: 'quantity must be a whole number of at least 1' });
      }
      return json(ctx.res, 200, { total_cents: product.price_cents * quantity, build: s6mode });
    }

    // VULNERABLE: any number that parses. -3 is a number.
    json(ctx.res, 200, { total_cents: product.price_cents * quantity, build: 'vuln' });
  });

  // The order workflow: new -> paid -> shipped. Payment is step two.
  router.post('/api/orders/:id/status', (ctx) => {
    if (!ctx.user) return json(ctx.res, 401, { error: 'login required' });
    const order = db.prepare('SELECT * FROM orders WHERE id = ?').get(ctx.params.id);
    if (!order) return json(ctx.res, 404, { error: 'not found' });
    const wanted = String(ctx.body.status || '');

    if (lab.mode('s6', ctx.req) === 'fixed') {
      // Fixed: the server owns the transitions. A user may cancel a new order
      // and nothing else; 'paid' only comes from the payment handler, 'shipped'
      // only from staff.
      if (order.user_id !== ctx.user.id) return json(ctx.res, 404, { error: 'not found' });
      if (wanted === 'cancelled' && order.status === 'new') {
        db.prepare("UPDATE orders SET status = 'cancelled' WHERE id = ?").run(order.id);
        return json(ctx.res, 200, { status: 'cancelled', build: 'fixed' });
      }
      return json(ctx.res, 409, { error: `cannot move ${order.status} to ${wanted}` });
    }

    // VULNERABLE: whatever status the client names is the status.
    db.prepare('UPDATE orders SET status = ? WHERE id = ?').run(wanted, order.id);
    json(ctx.res, 200, { status: wanted, build: 'vuln', paid: false });
  });
};

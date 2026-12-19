// Station 5 — Authorization. The centre of the series.
//
// Authentication said who you are. Authorization says what this person, in this
// tenant, may do to this object. Three questions, three checks, and the app has
// to answer all three on every request:
//
//   object   is this row mine?            -> /orders/:id        (BOLA)
//   function may I call this at all?      -> /admin/users       (BFLA)
//   tenant   is this row inside my shop?  -> /api/tenant/orders (tenant break)
//
// THE MISSING CHECKS (vulnerable build): the order is looked up by id alone, the
// admin page checks only that you are logged in, and the tenant report filters
// by nothing. Each one is a single missing condition in a single SQL statement.
const { json, html, page, redirect } = require('../http');
const { escapeHtml } = require('../util');

const money = (cents) => (cents / 100).toFixed(2);

module.exports = function register(router, { db, lab }) {
  const needLogin = (ctx) => {
    if (ctx.user) return false;
    redirect(ctx.res, 303, '/login?next=' + encodeURIComponent(ctx.path));
    return true;
  };

  // The list. Both builds show only your own orders: the bug is one row down.
  router.get('/orders', (ctx) => {
    if (needLogin(ctx)) return;
    const rows = db.prepare('SELECT id, total_cents, status FROM orders WHERE user_id = ? ORDER BY id').all(ctx.user.id);
    html(ctx.res, 200, page('Orders', `
      <h1>Your orders</h1>
      <ul>${rows.map((o) => `<li><a href="/orders/${o.id}">Order ${o.id}</a> — ${money(o.total_cents)} — ${escapeHtml(o.status)}</li>`).join('') || '<li>none</li>'}</ul>
      <p>Order 1001 belongs to alice (tenant acme). Order 2001 belongs to bob (tenant globex).</p>`, ctx.user));
  });

  // ---- object level -------------------------------------------------------
  // `screen` says which door the request came through: the page, or the API.
  function loadOrder(ctx, id, screen) {
    const mode = lab.mode('s5', ctx.req);

    if (mode === 'naive') {
      // THE FIX THAT FAILS: the ownership check was added to the page that was
      // on screen during the episode, and not to the API behind it. The bug is
      // still there, one URL over.
      if (screen === 'page') {
        return db.prepare('SELECT * FROM orders WHERE id = ? AND user_id = ? AND tenant_id = ?')
          .get(id, ctx.user.id, ctx.user.tenant_id);
      }
      return db.prepare('SELECT * FROM orders WHERE id = ?').get(id);
    }

    if (mode === 'fixed') {
      // Fixed: the row is only found if it is mine AND in my tenant. Both
      // conditions are in the WHERE clause, so a row that is not mine does not
      // exist as far as this request is concerned.
      return db.prepare('SELECT * FROM orders WHERE id = ? AND user_id = ? AND tenant_id = ?')
        .get(id, ctx.user.id, ctx.user.tenant_id);
    }
    // VULNERABLE: id only. Any logged-in user can name any order.
    return db.prepare('SELECT * FROM orders WHERE id = ?').get(id);
  }

  router.get('/orders/:id', (ctx) => {
    if (needLogin(ctx)) return;
    const order = loadOrder(ctx, ctx.params.id, 'page');
    if (!order) return html(ctx.res, 404, page('Not found', '<h1>404</h1><p>No such order.</p>', ctx.user));
    html(ctx.res, 200, page('Order ' + order.id, `
      <h1>Order ${order.id}</h1>
      <p>Owner user id: <strong>${order.user_id}</strong> · tenant <strong>${order.tenant_id}</strong></p>
      <p>Total: ${money(order.total_cents)} · status ${escapeHtml(order.status)}</p>
      <p>Ship to: ${escapeHtml(order.address)}</p>`, ctx.user));
  });

  router.get('/api/orders/:id', (ctx) => {
    if (!ctx.user) return json(ctx.res, 401, { error: 'login required' });
    const order = loadOrder(ctx, ctx.params.id, 'api');
    if (!order) return json(ctx.res, 404, { error: 'not found' });
    json(ctx.res, 200, { order, build: lab.mode('s5', ctx.req) });
  });

  // ---- function level -----------------------------------------------------
  router.get('/admin/users', (ctx) => {
    if (needLogin(ctx)) return;
    if (lab.mode('s5', ctx.req) === 'fixed' && ctx.user.role !== 'admin') {
      // Fixed: the role is checked on the server, on the route itself.
      return json(ctx.res, 403, { error: 'admins only' });
    }
    // VULNERABLE: logged in is treated as allowed, and the tenant is not a
    // condition at all.
    const users = lab.mode('s5', ctx.req) === 'fixed'
      ? db.prepare('SELECT id, tenant_id, email, role FROM users WHERE tenant_id = ? ORDER BY id').all(ctx.user.tenant_id)
      : db.prepare('SELECT id, tenant_id, email, role FROM users ORDER BY id').all();
    if (ctx.path.startsWith('/api/')) return json(ctx.res, 200, { users });
    html(ctx.res, 200, page('Users', `<h1>Users</h1>
      <table><tr><th>id</th><th>tenant</th><th>email</th><th>role</th></tr>
      ${users.map((u) => `<tr><td>${u.id}</td><td>${u.tenant_id}</td><td>${escapeHtml(u.email)}</td><td>${escapeHtml(u.role)}</td></tr>`).join('')}
      </table>`, ctx.user));
  });

  router.get('/api/admin/users', (ctx) => {
    if (!ctx.user) return json(ctx.res, 401, { error: 'login required' });
    if (lab.mode('s5', ctx.req) === 'fixed' && ctx.user.role !== 'admin') {
      return json(ctx.res, 403, { error: 'admins only' });
    }
    // Fixed: the tenant comes from the session here too. This route and the
    // page above are two handlers for one idea, which is why the first fix
    // landed on the page and left this one open.
    const users = lab.mode('s5', ctx.req) === 'fixed'
      ? db.prepare('SELECT id, tenant_id, email, role FROM users WHERE tenant_id = ? ORDER BY id').all(ctx.user.tenant_id)
      : db.prepare('SELECT id, tenant_id, email, role FROM users ORDER BY id').all();
    json(ctx.res, 200, { users, build: lab.mode('s5', ctx.req) });
  });

  // ---- tenant level -------------------------------------------------------
  // An admin's report of their own shop. The admin may see every order in their
  // tenant and nothing from the other one.
  router.get('/api/tenant/orders', (ctx) => {
    if (!ctx.user) return json(ctx.res, 401, { error: 'login required' });
    if (ctx.user.role !== 'admin') return json(ctx.res, 403, { error: 'admins only' });

    const rows = lab.mode('s5', ctx.req) === 'fixed'
      // Fixed: the tenant comes from the session, never from the request.
      ? db.prepare('SELECT id, tenant_id, user_id, total_cents FROM orders WHERE tenant_id = ? ORDER BY id').all(ctx.user.tenant_id)
      // VULNERABLE: no tenant condition. It is "all orders", not "my tenant's orders".
      : db.prepare('SELECT id, tenant_id, user_id, total_cents FROM orders ORDER BY id').all();

    json(ctx.res, 200, { tenant: ctx.user.tenant_id, orders: rows, build: lab.mode('s5', ctx.req) });
  });
};

// s17.js — the parameter that comes back, and the page that renders it.
//
// The class: a query parameter is written into the HTML body. When it is written as markup, the
// browser parses it, and a payload becomes a script in the page the user is reading. Reflected
// XSS and HTML injection are the same surface at different severities: one runs code, the other
// changes the page.
//
// vuln   write the parameter into the body as it arrived.
// fixed  escape it, so the browser shows the text the user typed and parses nothing.
const ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
const escapeHtml = (s) => String(s).replace(/[&<>"']/g, (c) => ESCAPES[c]);

function page(title, body, user) {
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>${escapeHtml(title)} · Security Lab</title>
<link rel="stylesheet" href="/style.css"></head>
<body>
<header><a class="brand" href="/">NileShop <small>(teaching lab)</small></a>
<nav><a href="/products">Products</a><a href="/search">Search</a>${user ? '<a href="/dashboard">Account</a>' : '<a href="/login">Sign in</a>'}</nav>
</header>
<main>${body}</main>
</body></html>`;
}

function html(res, status, body) {
  res.writeHead(status, { 'Content-Type': 'text/html; charset=utf-8', 'Content-Length': Buffer.byteLength(body) });
  res.end(body);
}

module.exports = function register(router, { db, lab }) {
  router.get('/search', (ctx) => {
    const q = String(ctx.query.get('q') || '');
    const mode = lab.mode('s17', ctx.req);
    const rows = db.prepare('SELECT id, name, price_cents FROM products ORDER BY id').all();
    const results = rows.map((p) => `<li><a href="/products/${p.id}">${escapeHtml(p.name)}</a> — ${(p.price_cents / 100).toFixed(2)}</li>`).join('');

    if (mode === 'fixed') {
      return html(ctx.res, 200, page('Search', `<h1>Search</h1>
<form method="get" action="/search"><input name="q" value="${escapeHtml(q)}"><button>Search</button></form>
<p>Results for <strong>${escapeHtml(q)}</strong>:</p><ul>${results}</ul>`, ctx.user));
    }

    // VULNERABLE: the parameter is written into the body as markup. The search box echoes it in
    // the input value and the summary line writes it again, unescaped, which is what a browser
    // parses as a tag.
    return html(ctx.res, 200, page('Search', `<h1>Search</h1>
<form method="get" action="/search"><input name="q" value="${q}"><button>Search</button></form>
<p>Results for <strong>${q}</strong>:</p><ul>${results}</ul>`, ctx.user));
  });
};

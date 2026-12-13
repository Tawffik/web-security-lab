// TicketBox — the third-party target for the transfer episode.
//
// This is NOT part of the lab app. It stands in for "an application that is not
// yours": the viewer gets it as a black box, hunts the same classes they learned
// on the lab, and writes the report. The fix is in the report, not in this file.
//
// It is original code written for this lab. It is not a copy of, or a client
// for, any real product or host, and it only listens on 127.0.0.1. It is
// deliberately vulnerable: never expose it, never deploy it.
//
// Three bugs, one per class from the series:
//   1. GET /tickets/:id     -> any logged-in user reads any ticket   (BOLA, s5)
//   2. GET /search?q=       -> the term is reflected unescaped       (XSS, s8)
//   3. GET /login?next=     -> the destination is used as it arrives (redirect, s1)
//
// And one sink that looks like the fourth bug and is not:
//   4. GET /invoice?id=     -> the value is cast to an integer before it
//      reaches the path, so "../../secret.txt" never becomes a path. It is a
//      measured negative, and the exercise expects you to record it as one.
const http = require('node:http');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const PORT = Number(process.env.PORT || 4000);

const users = [
  { id: 1, email: 'sam@ticketbox.test', password: 'sam123', name: 'Sam' },
  { id: 2, email: 'ada@ticketbox.test', password: 'ada123', name: 'Ada' }
];

const tickets = [
  { id: 1, user_id: 1, subject: 'Invoice for March is wrong', body: 'We were billed twice for the same seat.', internal_note: 'Refund approved by finance, do not mention in public reply.' },
  { id: 2, user_id: 2, subject: 'Cannot reset my password', body: 'The reset link expired in one minute.', internal_note: 'Known bug, ticket opened with engineering.' }
];

const sessions = new Map();

// The invoices the download route serves, and one file it must never reach.
const INVOICE_DIR = path.join(__dirname, 'data', 'invoices');
fs.mkdirSync(INVOICE_DIR, { recursive: true });
fs.writeFileSync(path.join(INVOICE_DIR, '1.txt'), 'Invoice 1: 420.00, paid.\n');
fs.writeFileSync(path.join(INVOICE_DIR, '2.txt'), 'Invoice 2: 180.00, unpaid.\n');
fs.writeFileSync(path.join(__dirname, 'data', 'secret.txt'), 'INTERNAL: payroll export, do not share.\n');

const page = (title, body) => `<!doctype html>
<html><head><meta charset="utf-8"><title>${title} · TicketBox</title>
<style>body{font:16px/1.5 system-ui;max-width:44rem;margin:2rem auto;padding:0 1rem}
input,button{font:inherit;padding:.3rem .5rem} pre{background:#f4f4f4;padding:1rem}</style></head>
<body><h1>TicketBox</h1>${body}</body></html>`;

function cookies(req) {
  const out = {};
  for (const part of String(req.headers.cookie || '').split(';')) {
    const i = part.indexOf('=');
    if (i > 0) out[part.slice(0, i).trim()] = part.slice(i + 1).trim();
  }
  return out;
}

function body(req) {
  return new Promise((resolve) => {
    let raw = '';
    req.on('data', (c) => { raw += c; });
    req.on('end', () => {
      if (String(req.headers['content-type'] || '').includes('application/json')) {
        try { return resolve(JSON.parse(raw || '{}')); } catch { return resolve({}); }
      }
      resolve(Object.fromEntries(new URLSearchParams(raw)));
    });
  });
}

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost');
  const sid = cookies(req).tbid;
  const user = sessions.has(sid) ? users.find((u) => u.id === sessions.get(sid)) : null;
  const send = (status, html, headers = {}) => {
    res.writeHead(status, { 'Content-Type': 'text/html; charset=utf-8', ...headers });
    res.end(html);
  };
  const redirect = (status, location) => {
    res.writeHead(status, { Location: location });
    res.end('redirecting');
  };

  if (url.pathname === '/' && req.method === 'GET') {
    return send(200, page('Home', user
      ? `<p>Signed in as ${user.name}. <a href="/tickets">Your tickets</a></p>`
      : `<p><a href="/login">Log in</a></p>`));
  }

  if (url.pathname === '/login' && req.method === 'GET') {
    const next = url.searchParams.get('next') || '/tickets';
    return send(200, page('Log in', `
      <form method="post" action="/login?next=${encodeURIComponent(next)}">
        <p><input name="email" value="sam@ticketbox.test"></p>
        <p><input name="password" type="password" value="sam123"></p>
        <p><button>Log in</button></p>
      </form>`));
  }

  if (url.pathname === '/login' && req.method === 'POST') {
    const form = await body(req);
    const found = users.find((u) => u.email === form.email && u.password === form.password);
    if (!found) return send(401, page('Log in', '<p>Wrong email or password.</p>'));
    const id = crypto.randomBytes(8).toString('hex');
    sessions.set(id, found.id);
    // BUG 3: the destination arrives in the query string and is used as-is.
    const next = url.searchParams.get('next') || '/tickets';
    res.setHeader('Set-Cookie', `tbid=${id}; Path=/; HttpOnly`);
    return redirect(302, next);
  }

  if (url.pathname === '/tickets') {
    if (!user) return redirect(302, '/login');
    const mine = tickets.filter((t) => t.user_id === user.id);
    return send(200, page('Your tickets', `<ul>${mine.map((t) => `<li><a href="/tickets/${t.id}">${t.subject}</a></li>`).join('')}</ul>
      <p>Invoices: <a href="/invoice?id=1">1</a> · <a href="/invoice?id=2">2</a></p>`));
  }

  if (url.pathname.startsWith('/tickets/')) {
    if (!user) return redirect(302, '/login');
    // BUG 1: the ticket is looked up by id and nobody asks whose it is.
    const ticket = tickets.find((t) => t.id === Number(url.pathname.split('/')[2]));
    if (!ticket) return send(404, page('Not found', '<p>No such ticket.</p>'));
    return send(200, page(ticket.subject, `
      <h2>${ticket.subject}</h2>
      <p>${ticket.body}</p>
      <p><small>Internal note: ${ticket.internal_note}</small></p>`));
  }

  if (url.pathname === '/search') {
    const q = url.searchParams.get('q') || '';
    // BUG 2: the term is placed in the page as markup.
    return send(200, page('Search', `<p>No results for <strong>${q}</strong>.</p>
      <form method="get" action="/search"><input name="q"><button>Search</button></form>`));
  }

  // SINK 4, the negative. The value is a number by the time it is used, so the
  // path cannot be steered. Try ?id=../../secret.txt and record what you get.
  if (url.pathname === '/invoice') {
    if (!user) return redirect(302, '/login');
    const id = Number(url.searchParams.get('id'));
    if (!Number.isInteger(id) || id < 1) {
      return send(400, page('Invoice', '<p>Invoice id must be a whole number.</p>'));
    }
    const file = path.join(INVOICE_DIR, id + '.txt');
    if (!fs.existsSync(file)) return send(404, page('Invoice', '<p>No such invoice.</p>'));
    res.writeHead(200, { 'Content-Type': 'text/plain; charset=utf-8' });
    return res.end(fs.readFileSync(file));
  }

  if (url.pathname === '/logout') {
    sessions.delete(sid);
    return redirect(302, '/');
  }

  send(404, page('Not found', '<p>Nothing here.</p>'));
});

server.listen(PORT, '127.0.0.1', () => {
  console.log(`TicketBox (deliberately vulnerable target) on http://127.0.0.1:${PORT}`);
  console.log('  users: sam@ticketbox.test / sam123  ·  ada@ticketbox.test / ada123');
  console.log('  local only. Do not expose this.');
});

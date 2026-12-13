// http.js — response helpers and the one page layout.
// Nothing here decides anything about security; the features do.
const { escapeHtml } = require('./util');

function send(res, status, body, headers = {}) {
  const buf = Buffer.isBuffer(body) ? body : Buffer.from(String(body));
  res.writeHead(status, { 'Content-Length': buf.length, ...headers });
  res.end(buf);
}

function json(res, status, value, headers = {}) {
  send(res, status, JSON.stringify(value, null, 2), {
    'Content-Type': 'application/json; charset=utf-8',
    ...headers
  });
}

function text(res, status, value, headers = {}) {
  send(res, status, value, { 'Content-Type': 'text/plain; charset=utf-8', ...headers });
}

function html(res, status, value, headers = {}) {
  send(res, status, value, { 'Content-Type': 'text/html; charset=utf-8', ...headers });
}

function redirect(res, status, location, headers = {}) {
  // A redirect is the answer to "where next", and it is where station 1 lives.
  send(res, status, `Redirecting to ${location}`, { Location: location, ...headers });
}

// The layout every page uses. `user` is the logged-in row or null.
function page(title, bodyHtml, user) {
  const nav = user
    ? `<span class="who">${escapeHtml(user.email)} · tenant ${user.tenant_id} · ${escapeHtml(user.role)}</span>
       <a href="/orders">Orders</a> <a href="/lab">Lab</a>
       <form method="post" action="/logout" class="inline"><button>Log out</button></form>`
    : `<a href="/login">Log in</a>`;
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>${escapeHtml(title)} · Security Lab</title>
<link rel="stylesheet" href="/style.css"></head>
<body>
<header><a class="brand" href="/">NileShop <small>(teaching lab)</small></a><nav>${nav}</nav></header>
<main>${bodyHtml}</main>
<footer>Local only. Every demo here runs on this machine, on these two accounts.</footer>
</body></html>`;
}

module.exports = { send, json, text, html, redirect, page };

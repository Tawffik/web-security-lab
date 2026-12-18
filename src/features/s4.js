// Station 4 — Authentication: who are you, and how does the server know.
//
// Two features live here, both about the same question.
//
// 1. Sign-in with a second factor.
//    THE MISSING CHECK (vulnerable build): the session is marked authenticated
//    as soon as the password matches. The MFA screen is only a page the honest
//    user is shown; the server never requires it, so /dashboard opens directly.
//
// 2. Password reset.
//    THE MISSING CHECK (vulnerable build): the reset token never expires, is
//    never marked used, and has no attempt limit. Whoever reads it once can
//    replay it forever.
const crypto = require('node:crypto');
const { json, html, page, redirect } = require('../http');
const { escapeHtml, verifyPassword, hashPassword } = require('../util');

const RESET_TTL_SECONDS = 15 * 60;

function userByEmail(db, email) {
  return db.prepare('SELECT * FROM users WHERE email = ?').get(String(email || '').toLowerCase());
}

function code6() {
  return String(crypto.randomInt(0, 1000000)).padStart(6, '0');
}

module.exports = function register(router, { db, lab, outbox }) {
  // ---------------------------------------------------------------- sign in

  router.get('/login', (ctx) => {
    html(ctx.res, 200, page('Log in', `
      <h1>Log in</h1>
      <form method="post" action="/login">
        <input type="hidden" name="next" value="${escapeHtml(ctx.query.get('next') || '/dashboard')}">
        <label>Email <input name="email" value="alice@acme.test"></label>
        <label>Password <input name="password" type="password" value="alice123"></label>
        <button>Log in</button>
      </form>
      <p><a href="/reset">Forgot your password?</a></p>
      <p><small>alice has MFA on. bob does not, and is the account to use when the
      exercise is not about sign-in.</small></p>`, ctx.user));
  });

  router.post('/login', (ctx) => {
    const user = userByEmail(db, ctx.body.email);
    // Same answer for "no such user" and "wrong password": the reply should not
    // say which one it was. (Station 4's tips beat.)
    if (!user || !verifyPassword(String(ctx.body.password || ''), user.password_hash)) {
      return html(ctx.res, 401, page('Log in', `<h1>Wrong email or password</h1><p><a href="/login">Try again</a></p>`, ctx.user));
    }

    const next = String(ctx.body.next || '/dashboard');

    if (!user.mfa_enabled) {
      // "Remember me" is offered on the form. The vulnerable build issues a 30-day token and
      // the fixed build revokes it at sign-out; the token itself is the same in both.
      ctx.startSession(user.id, { remember: ctx.body.remember === 'on' });
      return redirect(ctx.res, 303, '/go?next=' + encodeURIComponent(next));
    }

    if (lab.mode('s4', ctx.req) !== 'vuln') {
      // Password correct, second factor still owed. The session exists so the
      // code can be checked against it, but it is not authenticated yet. Both
      // patched builds write this; only the fixed one refuses to resolve it.
      const code = code6();
      ctx.startSession(user.id, { authenticated: false, mfaPending: true, mfaCode: code });
      outbox.push({ to: user.email, subject: 'Your login code', body: `Code: ${code}` });
      return redirect(ctx.res, 303, '/mfa');
    }

    // VULNERABLE: authenticated now. The MFA page is still shown, and its flag is
    // only used by the page, not by the server.
    const code = code6();
    ctx.startSession(user.id, { authenticated: true, mfaPending: true, mfaCode: code });
    outbox.push({ to: user.email, subject: 'Your login code', body: `Code: ${code}` });
    return redirect(ctx.res, 303, '/mfa');
  });

  router.get('/mfa', (ctx) => {
    if (!ctx.session) return redirect(ctx.res, 303, '/login');
    // The one page that exists to serve a session that is not an identity yet.
    html(ctx.res, 200, page('Second factor', `
      <h1>Enter the code</h1>
      <p>The code was "sent" to the fake inbox: <a href="/lab/outbox">/lab/outbox</a>.</p>
      <form method="post" action="/mfa">
        <label>Code <input name="code" inputmode="numeric"></label>
        <button>Continue</button>
      </form>`, ctx.user || ctx.pendingUser));
  });

  router.post('/mfa', (ctx) => {
    if (!ctx.session) return redirect(ctx.res, 303, '/login');
    const session = ctx.sessions.get(ctx.sid);
    if (String(ctx.body.code || '') !== session.mfaCode) {
      return html(ctx.res, 401, page('Second factor', '<h1>Wrong code</h1><p><a href="/mfa">Try again</a></p>', ctx.user));
    }
    session.authenticated = true;
    session.mfaPending = false;
    redirect(ctx.res, 303, '/dashboard');
  });

  router.post('/logout', (ctx) => {
    // Signing out ends the session. The question this surface exists for is whether it also
    // ends the remember token: the vulnerable build leaves it live, so the next request with
    // only that cookie is signed in again. The fixed build deletes it.
    const rmb = (String(ctx.req.headers.cookie || '').match(/(?:^|;\s*)rmb=([^;]+)/) || [])[1];
    if (rmb && lab.mode('s4', ctx.req) === 'fixed') ctx.rememberTokens.delete(rmb);
    ctx.endSession();
    redirect(ctx.res, 303, '/');
  });

  // A page that only opens for a fully authenticated session.
  router.get('/dashboard', (ctx) => {
    // A pending session has no identity now, so the page that would send it back
    // to the code page has to answer before the login redirect does.
    // The page half of the fix: the page that owns the factor asks the session,
    // in both patched builds. It is the naive patch's whole fix.
    if (ctx.pendingFactor && lab.mode('s4', ctx.req) !== 'vuln') {
      return redirect(ctx.res, 303, '/mfa');
    }
    if (!ctx.user) return redirect(ctx.res, 303, '/login');
    const pending = ctx.session && !ctx.session.authenticated;
    // VULNERABLE: a session that still owes a second factor is treated as logged in.
    const orders = db.prepare('SELECT id, total_cents, status FROM orders WHERE user_id = ?').all(ctx.user.id);
    html(ctx.res, 200, page('Dashboard', `
      <h1>Dashboard</h1>
      <p>Signed in as ${escapeHtml(ctx.user.email)}. Second factor owed: <strong>${ctx.session.mfaPending ? 'yes' : 'no'}</strong>.</p>
      <ul>${orders.map((o) => `<li>Order ${o.id} — ${(o.total_cents / 100).toFixed(2)} — ${escapeHtml(o.status)}</li>`).join('')}</ul>
      <p><a href="/orders">All orders</a></p>`, ctx.user));
  });

  // ---------------------------------------------------------------- password reset

  router.get('/reset', (ctx) => {
    html(ctx.res, 200, page('Reset password', `
      <h1>Reset your password</h1>
      <form method="post" action="/reset/request">
        <label>Email <input name="email" value="alice@acme.test"></label>
        <button>Send a reset link</button>
      </form>`, ctx.user));
  });

  router.post('/reset/request', (ctx) => {
    const user = userByEmail(db, ctx.body.email);
    // Always the same reply, whether or not the account exists.
    if (user) {
      const token = code6();
      db.prepare('UPDATE users SET reset_token = ?, reset_expires_at = ?, reset_used = 0, reset_attempts = 0 WHERE id = ?')
        .run(token, Math.floor(Date.now() / 1000) + RESET_TTL_SECONDS, user.id);
      outbox.push({ to: user.email, subject: 'Password reset', body: `Token: ${token}` });
    }
    html(ctx.res, 200, page('Reset password', `<h1>Check the inbox</h1>
      <p>If that account exists, a token was sent. Here it goes to <a href="/lab/outbox">/lab/outbox</a>.</p>
      <form method="post" action="/reset/confirm">
        <label>Email <input name="email" value="alice@acme.test"></label>
        <label>Token <input name="token"></label>
        <label>New password <input name="new_password" value="alice123"></label>
        <button>Set the new password</button>
      </form>`, ctx.user));
  });

  router.post('/reset/confirm', (ctx) => {
    const user = userByEmail(db, ctx.body.email);
    const token = String(ctx.body.token || '');
    if (!user) return json(ctx.res, 400, { error: 'invalid request' });

    if (lab.mode('s4', ctx.req) === 'fixed') {
      const now = Math.floor(Date.now() / 1000);
      const expired = !user.reset_expires_at || user.reset_expires_at < now;
      if (!user.reset_token || user.reset_token !== token || user.reset_used || expired) {
        db.prepare('UPDATE users SET reset_attempts = reset_attempts + 1 WHERE id = ?').run(user.id);
        return json(ctx.res, 400, { error: 'that token is not valid any more' });
      }
      // Single use: the token is cleared in the same statement that changes the
      // password, so a replay has nothing to match.
      db.prepare('UPDATE users SET password_hash = ?, reset_token = NULL, reset_expires_at = NULL, reset_used = 1 WHERE id = ?')
        .run(hashPassword(String(ctx.body.new_password || '')), user.id);
      // Every old session dies with the old password.
      for (const [sid, session] of ctx.sessions) if (session.userId === user.id) ctx.sessions.delete(sid);
      return json(ctx.res, 200, { changed: true, build: 'fixed' });
    }

    // VULNERABLE: the token is checked for equality and nothing else. No expiry,
    // no single use, no attempt limit.
    if (user.reset_token !== token) return json(ctx.res, 400, { error: 'bad token' });
    db.prepare('UPDATE users SET password_hash = ? WHERE id = ?')
      .run(hashPassword(String(ctx.body.new_password || '')), user.id);
    json(ctx.res, 200, { changed: true, build: 'vuln', token_still_valid: true });
  });
};

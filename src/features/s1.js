// Station 1 — Browser and URL handling.
//
// The feature: every page can send you somewhere else. After you log in, the
// app sends you back to where you were. The URL it sends you to arrives in the
// query string, which means the visitor controls it.
//
// THE MISSING CHECK (vulnerable build): the destination is used exactly as it
// arrived, so "next=https://evil.example" is a redirect off this site, and the
// visitor cannot tell it apart from the app's own link.
const { redirect, html, page } = require('../http');
const { escapeHtml } = require('../util');

// A destination is safe when it is a path on this site and nothing else.
// Three traps this has to survive, all of them real:
//   //evil.example   the browser reads this as scheme-relative -> evil.example
//   /\evil.example   browsers normalise the backslash to a slash -> same thing
//   https:/evil.example, javascript:...   an absolute URL in disguise
function safeNext(next) {
  if (typeof next !== 'string' || next.length === 0) return '/';
  if (next.includes('\\')) return null;            // backslash tricks
  if (!next.startsWith('/')) return null;          // absolute or scheme-relative
  if (next.startsWith('//')) return null;          // protocol-relative
  const base = 'http://lab.local';
  let parsed;
  try {
    parsed = new URL(next, base);
  } catch {
    return null;
  }
  if (parsed.origin !== base) return null;         // anything that resolved off-site

  // THE VALUE THAT ARRIVES IS NOT THE VALUE THAT LEAVES. The parser resolves dot
  // segments, so "/..//evil.example" is judged as an on-site URL and then handed
  // back as the pathname "//evil.example", which a browser reads as
  // scheme-relative and sends to evil.example. Judging the input cannot catch
  // that, because the input and the output mean different things.
  //
  // So the guard refuses a resolved pathname that a browser would read as
  // protocol-relative, and then re-resolves the exact string it is about to
  // return and refuses that too if it does not land on this origin. The check
  // belongs here, in the guard, so that every route that asks this question
  // inherits it rather than each call site remembering to re-check.
  if (parsed.pathname.startsWith('//')) return null;
  const safe = parsed.pathname + parsed.search + parsed.hash;
  let again;
  try {
    again = new URL(safe, base);
  } catch {
    return null;
  }
  if (again.origin !== base) return null;          // the string we would send moved
  return safe;
}

module.exports = function register(router, { lab }) {
  router.get('/go', (ctx) => {
    const next = ctx.query.get('next');
    const mode = lab.mode('s1', ctx.req);

    if (mode === 'naive') {
      // THE FIX THAT FAILS: refuse anything that looks like a URL.
      // It stops "https://evil.example" and lets "//evil.example" straight
      // through, because a scheme-relative URL does not look like one.
      if (/^[a-z][a-z0-9+.-]*:\/\//i.test(String(next || ''))) {
        return html(ctx.res, 400, page('Blocked', `
          <h1>Blocked: no external links here</h1>
          <p>That looks like a URL, so it was refused.</p>`, ctx.user));
      }
      return redirect(ctx.res, 302, next || '/');
    }

    if (mode === 'fixed') {
      const safe = safeNext(next);
      if (safe === null) {
        return html(ctx.res, 400, page('Blocked', `
          <h1>Blocked: that is not a path on this site</h1>
          <p>You asked to continue to <code>${escapeHtml(next)}</code>.
             The app only continues to paths it owns.</p>
          <p><a href="/">Home</a></p>`, ctx.user));
      }
      return redirect(ctx.res, 302, safe);
    }
    // VULNERABLE: no check at all. Whatever arrived in `next` is the Location.
    return redirect(ctx.res, 302, next || '/');
  });
};

module.exports.safeNext = safeNext;

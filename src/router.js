// router.js — method + path patterns. About forty lines, on purpose.
//
// Patterns are literal segments and :params:  '/orders/:id'.
// There is no middleware chain, no regex layer and no framework to read first.
function createRouter() {
  const routes = [];

  function add(method, pattern, handler) {
    routes.push({ method, segments: pattern.split('/').filter(Boolean), handler, pattern });
  }

  function match(method, pathname) {
    const parts = pathname.split('/').filter(Boolean);
    for (const route of routes) {
      if (route.method !== method) continue;
      if (route.segments.length !== parts.length) continue;
      const params = {};
      let ok = true;
      for (let i = 0; i < route.segments.length; i += 1) {
        const seg = route.segments[i];
        if (seg.startsWith(':')) params[seg.slice(1)] = decodeURIComponent(parts[i]);
        else if (seg !== parts[i]) { ok = false; break; }
      }
      if (ok) return { handler: route.handler, params, pattern: route.pattern };
    }
    return null;
  }

  return {
    get: (p, h) => add('GET', p, h),
    post: (p, h) => add('POST', p, h),
    patch: (p, h) => add('PATCH', p, h),
    del: (p, h) => add('DELETE', p, h),
    match,
    routes
  };
}

module.exports = { createRouter };

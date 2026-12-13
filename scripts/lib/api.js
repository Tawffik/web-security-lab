// api.js — the small HTTP client the pipeline uses.
// It talks to a running lab exactly like curl would, including the MFA step and
// multipart uploads, so a stage can prove something without a human.
const http = require('node:http');

function createApi(base) {
  const origin = new URL(base);

  function request(method, urlPath, { body, raw, headers = {}, cookie } = {}) {
    return new Promise((resolve, reject) => {
      const payload = raw != null ? raw : (body == null ? null : JSON.stringify(body));
      const req = http.request(origin.origin + urlPath, {
        method,
        headers: {
          ...(payload
            ? {
                'Content-Type': raw != null ? headers['content-type'] : 'application/json',
                'Content-Length': Buffer.byteLength(payload)
              }
            : {}),
          ...(cookie ? { Cookie: cookie } : {}),
          ...headers
        }
      }, (res) => {
        let text = '';
        res.on('data', (c) => { text += c; });
        res.on('end', () => resolve({ status: res.statusCode, headers: res.headers, body: text }));
      });
      req.on('error', reject);
      if (payload) req.write(payload);
      req.end();
    });
  }

  function cookieOf(res) {
    const raw = res.headers['set-cookie'];
    return raw ? String(raw[0] || raw).split(';')[0] : null;
  }

  async function lastOutboxCode(label) {
    const res = await request('GET', '/lab/outbox');
    const all = [...res.body.matchAll(new RegExp(label + ': (\\d{6})', 'g'))];
    return all.length ? all[all.length - 1][1] : null;
  }

  // Sign in, and finish the second factor if this account has one.
  async function login(email, password) {
    const first = await request('POST', '/login', { body: { email, password, next: '/dashboard' } });
    const cookie = cookieOf(first);
    if (first.headers.location === '/mfa') {
      const code = await lastOutboxCode('Code');
      await request('POST', '/mfa', { body: { code }, cookie });
    }
    return cookie;
  }

  function upload(filename, type, content, build) {
    const boundary = '----pipe' + Date.now() + Math.random().toString(16).slice(2);
    const raw = Buffer.concat([
      Buffer.from(`--${boundary}\r\nContent-Disposition: form-data; name="file"; filename="${filename}"\r\nContent-Type: ${type}\r\n\r\n`),
      Buffer.from(content),
      Buffer.from(`\r\n--${boundary}--\r\n`)
    ]);
    return request('POST', '/upload', {
      raw,
      headers: { 'content-type': `multipart/form-data; boundary=${boundary}`, 'x-lab-build': build }
    });
  }

  return { request, login, upload, base };
}

module.exports = { createApi };

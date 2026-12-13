// util.js — the small parts every feature needs. Plain functions, nothing clever.
const crypto = require('node:crypto');

// Passwords are hashed with scrypt from Node's standard library.
// No dependency, and the salt travels with the hash: "scrypt$<salt>$<hash>".
function hashPassword(password) {
  const salt = crypto.randomBytes(8).toString('hex');
  const hash = crypto.scryptSync(password, salt, 32).toString('hex');
  return `scrypt$${salt}$${hash}`;
}

function verifyPassword(password, stored) {
  const [scheme, salt, hash] = String(stored || '').split('$');
  if (scheme !== 'scrypt' || !salt || !hash) return false;
  const candidate = crypto.scryptSync(password, salt, 32);
  const expected = Buffer.from(hash, 'hex');
  return candidate.length === expected.length && crypto.timingSafeEqual(candidate, expected);
}

function newSessionId() {
  return crypto.randomBytes(16).toString('hex');
}

// Escape the five characters that break out of HTML text or an attribute.
// s8 asks whether every place that renders user input calls this.
function escapeHtml(value) {
  return String(value == null ? '' : value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function parseCookies(header) {
  const out = {};
  for (const part of String(header || '').split(';')) {
    const i = part.indexOf('=');
    if (i > 0) out[part.slice(0, i).trim()] = decodeURIComponent(part.slice(i + 1).trim());
  }
  return out;
}

function cookie(name, value, opts = {}) {
  const bits = [`${name}=${encodeURIComponent(value)}`, 'Path=/'];
  if (opts.maxAge != null) bits.push(`Max-Age=${opts.maxAge}`);
  // s4/s8: these two flags are what a browser needs to keep the cookie away
  // from JavaScript and off plain HTTP. The vulnerable build leaves them out.
  if (opts.httpOnly) bits.push('HttpOnly');
  if (opts.sameSite) bits.push(`SameSite=${opts.sameSite}`);
  return bits.join('; ');
}

// Read a request body. JSON and urlencoded only, capped at 1 MB.
function readBody(req) {
  return new Promise((resolve, reject) => {
    let raw = '';
    req.on('data', (chunk) => {
      raw += chunk;
      if (raw.length > 1024 * 1024) {
        reject(new Error('body too large'));
        req.destroy();
      }
    });
    req.on('end', () => {
      const type = String(req.headers['content-type'] || '');
      try {
        if (type.includes('application/json')) resolve(raw ? JSON.parse(raw) : {});
        else resolve(Object.fromEntries(new URLSearchParams(raw)));
      } catch (err) {
        reject(new Error('bad body: ' + err.message));
      }
    });
    req.on('error', reject);
  });
}

// Uploads are bytes, not text, so they get their own reader. 5 MB cap.
function readRawBody(req, limit = 5 * 1024 * 1024) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let size = 0;
    req.on('data', (chunk) => {
      size += chunk.length;
      if (size > limit) {
        reject(new Error('upload too large'));
        req.destroy();
      } else {
        chunks.push(chunk);
      }
    });
    req.on('end', () => resolve(Buffer.concat(chunks)));
    req.on('error', reject);
  });
}

module.exports = { hashPassword, verifyPassword, newSessionId, escapeHtml, parseCookies, cookie, readBody, readRawBody };

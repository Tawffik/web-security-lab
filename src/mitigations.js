// mitigations.js — controls that stop exploitation without touching the
// vulnerable line.
//
// This is the difference the pipeline has to make mechanical:
//
//   mitigation  a control in front of the feature: turn it off, drop the route,
//               restrict it by role, or filter the request at the edge. It
//               stops the attack today and it is reversible. It does not fix
//               anything, and the vulnerable line is still there.
//   patch       the missing check, in the code that needed it.
//
// Rules live in mitigations.json and are read on change, so a run can apply and
// revert one without restarting the server. The file is empty by default: a lab
// with a permanent WAF would hide the bugs it is meant to teach.
const fs = require('node:fs');
const path = require('node:path');

const FILE = path.join(__dirname, '..', 'mitigations.json');
let cache = { mtime: 0, rules: [] };

function loadRules() {
  let stat;
  try {
    stat = fs.statSync(FILE);
  } catch {
    return [];
  }
  if (stat.mtimeMs !== cache.mtime) {
    try {
      const parsed = JSON.parse(fs.readFileSync(FILE, 'utf8'));
      cache = { mtime: stat.mtimeMs, rules: Array.isArray(parsed) ? parsed : [] };
    } catch {
      cache = { mtime: stat.mtimeMs, rules: [] };
    }
  }
  return cache.rules;
}

function pathMatches(rule, ctx) {
  if (rule.method && rule.method !== ctx.method) return false;
  if (rule.path) return ctx.path === rule.path;
  if (rule.path_prefix) return ctx.path.startsWith(rule.path_prefix);
  return false;
}

function block(rule, status, message) {
  return { status: status || rule.status || 403, rule, message: message || rule.reason || 'blocked by mitigation ' + rule.id };
}

// Returns null when the request may continue, or {status, rule, message}.
function check(ctx) {
  for (const rule of loadRules()) {
    if (rule.type === 'drop-route' && pathMatches(rule, ctx)) {
      return block(rule, 404, 'no such endpoint');
    }

    if (rule.type === 'role' && pathMatches(rule, ctx)) {
      if (!ctx.user || ctx.user.role !== rule.role) {
        return block(rule, rule.status || 403, `this endpoint is restricted to ${rule.role}s`);
      }
    }

    if (rule.type === 'disable-feature' && pathMatches(rule, ctx)) {
      return block(rule, 503, 'this feature is turned off while it is being fixed');
    }

    if (rule.type === 'block-upload-name' && ctx.raw) {
      const names = [...String(ctx.raw.toString('latin1')).matchAll(/filename="([^"]*)"/g)].map((m) => m[1]);
      const hit = names.find((name) => (rule.contains || []).some((piece) => name.includes(piece)));
      if (hit) return block(rule, rule.status || 415, 'that file name is not accepted');
    }

    if (rule.type === 'block-upload-ext' && ctx.raw) {
      // A WAF-style content rule: look at what the upload claims its name is,
      // and refuse the extension. The vulnerable handler never sees the request.
      const names = [...String(ctx.raw.toString('latin1')).matchAll(/filename="([^"]*)"/g)].map((m) => m[1]);
      const hit = names.find((name) => (rule.extensions || []).includes(path.extname(name).toLowerCase()));
      if (hit) return block(rule, rule.status || 415, `uploads of type ${path.extname(hit)} are not accepted`);
    }
  }
  return null;
}

module.exports = { check, loadRules, FILE };

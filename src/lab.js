// lab.js — decides which build of each feature answers the request.
//
// Every feature asks lab.mode('s5') and gets back 'vuln' or 'fixed'.
// Three ways to choose, in order of precedence:
//   1. LAB_MODE=vuln|fixed in the environment  -> forces every feature (npm run vuln / npm run fixed)
//   2. x-lab-build: vuln|fixed request header  -> flips one request, handy for a proof pair in one terminal
//   3. lab.config.json                         -> the saved state, changed from the /lab page
const fs = require('node:fs');
const path = require('node:path');

const CONFIG_PATH = path.join(__dirname, '..', 'lab.config.json');

// The nine stations, in the order the series adds them.
const FEATURES = [
  { id: 's1', name: 'Browser and URL handling', attack: 'Open redirect' },
  { id: 's2', name: 'JavaScript and client-side', attack: 'Validation only in the browser' },
  { id: 's3', name: 'HTTP and routing', attack: 'Routing-header access bypass, cache poisoning' },
  { id: 's4', name: 'Authentication', attack: 'Reset-token reuse, MFA skip' },
  { id: 's5', name: 'Authorization', attack: 'BOLA, BFLA, tenant break' },
  { id: 's6', name: 'Business logic', attack: 'Negative quantity, mass assignment' },
  { id: 's7', name: 'API and database', attack: 'SQL injection, SSRF, path traversal' },
  { id: 's8', name: 'Client-side security', attack: 'Stored XSS, prototype pollution' },
  { id: 's9', name: 'Hunting workflow', attack: 'Information disclosure' },
  { id: 's10', name: 'File upload', attack: 'Filename traversal, uploaded HTML served inline' },
  { id: 's11', name: 'WebSocket', attack: 'No Origin check, no per-channel authorization' },
  { id: 's12', name: 'GraphQL', attack: 'Object access by id, field-level over-exposure' },
  { id: 's13', name: 'JWT', attack: 'alg:none, missing signature, no expiry' }
];

function readConfig() {
  try {
    const raw = JSON.parse(fs.readFileSync(CONFIG_PATH, 'utf8'));
    const out = {};
    for (const f of FEATURES) out[f.id] = raw[f.id] === 'fixed' ? 'fixed' : 'vuln';
    return out;
  } catch {
    const out = {};
    for (const f of FEATURES) out[f.id] = 'vuln';
    return out;
  }
}

function saveConfig(modes) {
  fs.writeFileSync(CONFIG_PATH, JSON.stringify(modes, null, 2) + '\n');
}

function createLab() {
  const forced = process.env.LAB_MODE === 'vuln' || process.env.LAB_MODE === 'fixed' ? process.env.LAB_MODE : null;
  let modes = readConfig();

  return {
    FEATURES,
    forced,
    all() {
      return { ...modes };
    },
    // The saved configuration, ignoring any per-request override.
    saved(id) {
      return modes[id];
    },
    // The build that answers this request.
    mode(id, req) {
      if (forced) return forced;
      const header = req && req.headers['x-lab-build'];
      if (header === 'vuln' || header === 'fixed') return header;
      return modes[id];
    },
    set(id, value) {
      if (!FEATURES.some((f) => f.id === id)) throw new Error('unknown feature ' + id);
      if (value !== 'vuln' && value !== 'fixed') throw new Error('mode must be vuln or fixed');
      modes[id] = value;
      saveConfig(modes);
    },
    setAll(value) {
      for (const f of FEATURES) modes[f.id] = value;
      saveConfig(modes);
    }
  };
}

module.exports = { createLab, FEATURES };

// lab.js — decides which build of each feature answers the request.
//
// Every feature asks lab.mode('s5') and gets back 'vuln', 'naive' or 'fixed'.
//
//   vuln   the feature as it was written first, with the check missing
//   naive  the patch a competent developer writes first, which the attack
//          survives. Only the stations that have one are listed in NAIVE.
//   fixed  the check that actually holds
// Three ways to choose, in order of precedence:
//   1. LAB_MODE=vuln|fixed in the environment  -> forces every feature (npm run vuln / npm run fixed)
//   2. x-lab-build: vuln|fixed request header  -> flips one request, handy for a proof pair in one terminal
//   3. lab.config.json                         -> the saved state, changed from the /lab page
const fs = require('node:fs');
const path = require('node:path');

const CONFIG_PATH = path.join(__dirname, '..', 'lab.config.json');

// The fourteen stations, in the order the series adds them.
// The stations with a "fix that fails" build. On the others, asking for naive
// gets you the vulnerable build, because there is nothing in between.
const NAIVE = ['s1', 's2', 's3', 's4', 's5', 's6', 's7', 's8', 's9', 's10', 's11', 's13', 's14', 's15', 's16', 's17'];

class NoSuchBuild extends Error {
  constructor(id, mode) {
    super(`station ${id} has no ${mode} build`);
    this.name = 'NoSuchBuild';
    this.station = id;
    this.mode = mode;
  }
}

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
  { id: 's13', name: 'JWT', attack: 'alg:none, missing signature, no expiry' },
  { id: 's14', name: 'Agent tool surface (MCP)', attack: 'Tool takes its identity from the arguments' },
  { id: 's15', name: 'Single-use token', attack: 'Double redeem: check and use are two steps' },
  { id: 's16', name: 'Cross-origin trust', attack: 'Origin reflected with credentials allowed' },
  { id: 's17', name: 'Reflected parameter', attack: 'A query parameter written into the HTML body as markup' }
];

function readConfig() {
  try {
    const raw = JSON.parse(fs.readFileSync(CONFIG_PATH, 'utf8'));
    const out = {};
    for (const f of FEATURES) {
      const saved = raw[f.id];
      // All three states have to survive a restart. Reading only "fixed" and
      // defaulting everything else to vuln meant a naive build chosen from the
      // panel came back vulnerable on the next start: the panel's own naive
      // button was broken by this line.
      out[f.id] = saved === 'fixed' ? 'fixed'
        : (saved === 'naive' && NAIVE.includes(f.id)) ? 'naive'
          : 'vuln';
    }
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
  const requested = process.env.LAB_MODE;
  const forced = ['vuln', 'naive', 'fixed'].includes(requested) ? requested : null;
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
    // For the cross-cutting reads that ask about a station the request is not
    // about (the response header, the front-controller gate): honour a mode only
    // if that station has it, otherwise fall back to the saved build.
    quiet(id, req) {
      if (forced) return forced;
      const header = req && req.headers['x-lab-build'];
      if (header === 'vuln' || header === 'fixed') return header;
      if (header === 'naive' && NAIVE.includes(id)) return header;
      return modes[id];
    },
    hasNaive(id) {
      return NAIVE.includes(id);
    },
    mode(id, req) {
      if (forced) return forced;
      const header = req && req.headers['x-lab-build'];
      if (['vuln', 'naive', 'fixed'].includes(header)) {
        // A station with no branch for a mode must not answer as if it had one.
        // The label goes on the frame, so a mode that does not exist would be a
        // vuln take with a lying label: refuse it and let the request see why.
        if (header === 'naive' && !NAIVE.includes(id)) throw new NoSuchBuild(id, header);
        return header;
      }
      return modes[id];
    },
    set(id, value) {
      if (!FEATURES.some((f) => f.id === id)) throw new Error('unknown feature ' + id);
      if (!['vuln', 'naive', 'fixed'].includes(value)) throw new Error('mode must be vuln, naive or fixed');
      modes[id] = value;
      saveConfig(modes);
    },
    setAll(value) {
      for (const f of FEATURES) modes[f.id] = value;
      saveConfig(modes);
    }
  };
}

module.exports = { createLab, FEATURES, NAIVE, NoSuchBuild };

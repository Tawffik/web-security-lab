// instance.js — one secret per learner instance, and the numbers derived from it.
//
// The seed used to be the same on every machine: alice owned order 1001, bob
// owned 2001, and a finding written on one laptop replayed exactly on the next.
// This module is the only place that changes. When LAB_INSTANCE_SECRET is set,
// the seeded ids are derived from it, so a finding recorded against one
// instance names objects that do not exist in another, and its control fails
// before its attack is believed.
//
// Nothing a station checks reads this. It changes the seed, not the rules, and
// with no secret set every id is the one it always was.
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

// How far apart two instances' ids are for each kind of row.
const STEP = { tenant: 10, user: 100, product: 1000, order: 10000 };

function readSecret() {
  if (process.env.LAB_INSTANCE_SECRET) return String(process.env.LAB_INSTANCE_SECRET);
  try {
    const dir = process.env.DATA_DIR || path.join(__dirname, '..', 'data', 'default');
    const raw = JSON.parse(fs.readFileSync(path.join(dir, 'instance.json'), 'utf8'));
    return raw.secret ? String(raw.secret) : null;
  } catch {
    return null;
  }
}

const secret = readSecret();

function digest(kind) {
  return crypto.createHmac('sha256', secret).update(String(kind)).digest().readUInt32BE(0);
}

// The seeded id for `base`, shifted by this instance's secret. Relationships do
// not change: the row that was 1001 is still the same row to every check.
function id(kind, base) {
  if (!secret) return base;
  return base + (1 + (digest(kind) % 900)) * (STEP[kind] || 1);
}

// A public name for the instance. It is a hash, so it can be written in a
// finding and compared without carrying the secret anywhere.
function fingerprint() {
  return crypto.createHash('sha256').update(secret || 'unseeded-instance').digest('hex').slice(0, 16);
}

module.exports = { id, fingerprint, seeded: Boolean(secret) };

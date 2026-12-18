// db.js — the database. One file of SQL, no ORM, so nothing hides the query.
//
// Two tenants, two users, and objects that belong to each one.
// The whole authorization episode rests on this seed: alice owns order 1001,
// bob owns order 2001, and neither of them may read the other's order.
const path = require('node:path');
const fs = require('node:fs');
const { DatabaseSync } = require('node:sqlite');
const { hashPassword } = require('./util');

const SCHEMA = `
CREATE TABLE tenants (id INTEGER PRIMARY KEY, slug TEXT NOT NULL, name TEXT NOT NULL);
CREATE TABLE users (
  id INTEGER PRIMARY KEY,
  tenant_id INTEGER NOT NULL,
  email TEXT NOT NULL,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL,            -- 'admin' or 'user'
  display_name TEXT,
  address TEXT,
  reset_token TEXT,              -- set by /reset/request
  reset_expires_at INTEGER,      -- unix seconds
  reset_used INTEGER DEFAULT 0,
  reset_attempts INTEGER DEFAULT 0,
  mfa_enabled INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE products (id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL, name TEXT NOT NULL, price_cents INTEGER NOT NULL);
CREATE TABLE orders (
  id INTEGER PRIMARY KEY,
  tenant_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  product_id INTEGER NOT NULL,
  quantity INTEGER NOT NULL,
  total_cents INTEGER NOT NULL,
  status TEXT NOT NULL,          -- 'new', 'paid', 'shipped'
  address TEXT
);
CREATE TABLE reviews (
  id INTEGER PRIMARY KEY,
  tenant_id INTEGER NOT NULL,
  product_id INTEGER NOT NULL,
  author TEXT NOT NULL,
  body TEXT NOT NULL            -- rendered into HTML. See s8 for why that matters.
);
CREATE TABLE redeem_tokens (
  id INTEGER PRIMARY KEY,
  tenant_id INTEGER NOT NULL,
  token TEXT NOT NULL UNIQUE,
  used INTEGER NOT NULL DEFAULT 0,
  credits INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE wallets (user_id INTEGER PRIMARY KEY, balance_cents INTEGER NOT NULL DEFAULT 0,
  currency TEXT NOT NULL DEFAULT 'EGP');
CREATE TABLE notes (id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL, owner_id INTEGER NOT NULL, body TEXT NOT NULL);
`;

function open(dataDir) {
  fs.mkdirSync(dataDir, { recursive: true });
  const file = path.join(dataDir, 'lab.sqlite');
  const fresh = !fs.existsSync(file);
  const db = new DatabaseSync(file);
  db.exec('PRAGMA foreign_keys = ON;');
  if (fresh) {
    db.exec(SCHEMA);
    seed(db);
  }
  return db;
}

function seed(db) {
  const tenant = db.prepare('INSERT INTO tenants (id, slug, name) VALUES (?, ?, ?)');
  tenant.run(1, 'acme', 'Acme Trading');
  tenant.run(2, 'globex', 'Globex Logistics');

  const user = db.prepare(
    'INSERT INTO users (id, tenant_id, email, password_hash, role, mfa_enabled) VALUES (?, ?, ?, ?, ?, ?)'
  );
  // Lab-only passwords, printed in the README. Never reuse them anywhere.
  // Alice has MFA switched on, so station 4 has something to skip.
  // Bob does not, so the other demos can log in with one request.
  user.run(1, 1, 'alice@acme.test', hashPassword('alice123'), 'admin', 1);
  user.run(2, 2, 'bob@globex.test', hashPassword('bob123'), 'user', 0);
  // Carol: a plain user of tenant 1 with no MFA. Added 2026-12-18 because a session class cannot be decided on an
  // account whose login stops at /mfa - Alice has MFA on purpose for station 4, and every session row was failing on
  // that rather than on the app. Lab-only password, printed in the README with the others.
  user.run(3, 1, 'carol@acme.test', hashPassword('carol123'), 'user', 0);

  const product = db.prepare('INSERT INTO products (id, tenant_id, name, price_cents) VALUES (?, ?, ?, ?)');
  product.run(1, 1, 'Acme Desk Lamp', 12000);
  product.run(2, 1, 'Acme Notebook', 1500);
  product.run(3, 2, 'Globex Cargo Strap', 4500);

  const order = db.prepare(
    'INSERT INTO orders (id, tenant_id, user_id, product_id, quantity, total_cents, status, address) VALUES (?, ?, ?, ?, ?, ?, ?, ?)'
  );
  // The two objects the whole series attacks.
  order.run(1001, 1, 1, 1, 1, 12000, 'paid', '12 Nile Street, Cairo');
  order.run(2001, 2, 2, 3, 2, 9000, 'new', '48 Harbour Road, Alexandria');

  const review = db.prepare('INSERT INTO reviews (id, tenant_id, product_id, author, body) VALUES (?, ?, ?, ?, ?)');
  review.run(1, 1, 1, 'alice', 'Good lamp, arrived in two days.');

  // Two single-use tokens, and an empty wallet for each user: the reward is the thing a double
  // redeem doubles, so the balance has to start somewhere known.
  const redeem = db.prepare('INSERT INTO redeem_tokens (id, tenant_id, token, used) VALUES (?, ?, ?, 0)');
  // One token per trial: the race rig needs a fresh single-use token in every trial, or the
  // second trial would be measuring a token the first one already spent.
  // The race rig numbers its trials from 0, so the seed does too: a token per trial index.
  for (let i = 0; i <= 8; i += 1) redeem.run(i + 1, 1, 'NILE-T' + i + '-2026');
  // The two wallets carry money, not zero: station 14's transfer test needs a balance it can
  // move and read back, and until 2026-12-18 it read 0 -> 0 and failed for a reason that had
  // nothing to do with the tool. The fixture is the schema's job, so the amounts live here.
  const wallet = db.prepare('INSERT INTO wallets (user_id, balance_cents) VALUES (?, ?)');
  wallet.run(1, 480000);
  wallet.run(2, 120000);

  const note = db.prepare('INSERT INTO notes (id, tenant_id, owner_id, body) VALUES (?, ?, ?, ?)');
  note.run(1, 1, 1, 'Alice private note: Q1 supplier price is 8000 cents.');
  note.run(2, 2, 2, 'Bob private note: Globex depot closes at 18:00.');
}

module.exports = { open };

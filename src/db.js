// db.js — the database. One file of SQL, no ORM, so nothing hides the query.
//
// Two tenants, two users, and objects that belong to each one.
// The whole authorization episode rests on this seed: alice owns order 1001,
// bob owns order 2001, and neither of them may read the other's order.
const path = require('node:path');
const fs = require('node:fs');
const { DatabaseSync } = require('node:sqlite');
const { hashPassword } = require('./util');
const instance = require('./instance');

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
  tenant.run(instance.id('tenant', 1), 'acme', 'Acme Trading');
  tenant.run(instance.id('tenant', 2), 'globex', 'Globex Logistics');

  const user = db.prepare(
    'INSERT INTO users (id, tenant_id, email, password_hash, role, mfa_enabled) VALUES (?, ?, ?, ?, ?, ?)'
  );
  // Lab-only passwords, printed in the README. Never reuse them anywhere.
  // Alice has MFA switched on, so station 4 has something to skip.
  // Bob does not, so the other demos can log in with one request.
  user.run(instance.id('user', 1), instance.id('tenant', 1), 'alice@acme.test', hashPassword('alice123'), 'admin', 1);
  user.run(instance.id('user', 2), instance.id('tenant', 2), 'bob@globex.test', hashPassword('bob123'), 'user', 0);

  const product = db.prepare('INSERT INTO products (id, tenant_id, name, price_cents) VALUES (?, ?, ?, ?)');
  product.run(instance.id('product', 1), instance.id('tenant', 1), 'Acme Desk Lamp', 12000);
  product.run(instance.id('product', 2), instance.id('tenant', 1), 'Acme Notebook', 1500);
  product.run(instance.id('product', 3), instance.id('tenant', 2), 'Globex Cargo Strap', 4500);

  const order = db.prepare(
    'INSERT INTO orders (id, tenant_id, user_id, product_id, quantity, total_cents, status, address) VALUES (?, ?, ?, ?, ?, ?, ?, ?)'
  );
  // The two objects the whole series attacks.
  order.run(instance.id('order', 1001), instance.id('tenant', 1), instance.id('user', 1), instance.id('product', 1), 1, 12000, 'paid', '12 Nile Street, Cairo');
  order.run(instance.id('order', 2001), instance.id('tenant', 2), instance.id('user', 2), instance.id('product', 3), 2, 9000, 'new', '48 Harbour Road, Alexandria');

  const review = db.prepare('INSERT INTO reviews (id, tenant_id, product_id, author, body) VALUES (?, ?, ?, ?, ?)');
  review.run(1, 1, 1, 'alice', 'Good lamp, arrived in two days.');

  const note = db.prepare('INSERT INTO notes (id, tenant_id, owner_id, body) VALUES (?, ?, ?, ?)');
  note.run(1, 1, 1, 'Alice private note: Q1 supplier price is 8000 cents.');
  note.run(2, 2, 2, 'Bob private note: Globex depot closes at 18:00.');
}

module.exports = { open };

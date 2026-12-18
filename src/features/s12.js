// Station 12 — GraphQL.
//
// The feature: one endpoint, POST /graphql, that answers the queries the mobile
// client sends. A GraphQL query is a selection tree: which fields, of which
// object, with which arguments.
//
// The parser below understands the subset this app uses: nested selections,
// name: value arguments, numbers, strings and true/false/null. It is not a
// GraphQL implementation; it is the smallest thing that shows the security
// shape, which is that the CLIENT chooses the shape of the response.
//
// THE MISSING CHECKS (vulnerable build):
//   1. The `user(id:)` resolver returns any user. There is no "is this you".
//   2. The row is handed to the selection as-is, so a client that asks for
//      password_hash gets it. The schema is the API's data model, not its
//      contract.
const { json } = require('../http');
const { verifyPassword } = require('../util');

function tokenize(source) {
  const tokens = [];
  let i = 0;
  while (i < source.length) {
    const ch = source[i];
    if (/\s|,/.test(ch)) { i += 1; continue; }
    if ('{}():![]'.includes(ch)) { tokens.push({ type: ch }); i += 1; continue; }
    if (ch === '"') {
      let value = '';
      i += 1;
      while (i < source.length && source[i] !== '"') { value += source[i]; i += 1; }
      i += 1;
      tokens.push({ type: 'value', value });
      continue;
    }
    if (/[-0-9]/.test(ch)) {
      let value = '';
      while (i < source.length && /[-0-9.]/.test(source[i])) { value += source[i]; i += 1; }
      tokens.push({ type: 'value', value: Number(value) });
      continue;
    }
    if (/[A-Za-z_]/.test(ch)) {
      let value = '';
      while (i < source.length && /[A-Za-z0-9_]/.test(source[i])) { value += source[i]; i += 1; }
      tokens.push({ type: 'name', value });
      continue;
    }
    throw new Error('unexpected character ' + ch);
  }
  return tokens;
}

function parse(source) {
  const tokens = tokenize(source);
  let at = 0;
  const peek = () => tokens[at];
  const take = (type) => {
    const token = tokens[at];
    if (!token || (type && token.type !== type)) throw new Error('expected ' + (type || 'token'));
    at += 1;
    return token;
  };

  function selectionSet() {
    take('{');
    const fields = [];
    while (peek() && peek().type !== '}') fields.push(field());
    take('}');
    return fields;
  }

  function field() {
    const name = take('name').value;
    const args = {};
    if (peek() && peek().type === '(') {
      take('(');
      while (peek() && peek().type !== ')') {
        const key = take('name').value;
        take(':');
        const value = take('value').value;
        args[key] = value;
      }
      take(')');
    }
    const children = peek() && peek().type === '{' ? selectionSet() : [];
    return { name, args, children };
  }

  const fields = selectionSet();
  if (at !== tokens.length) throw new Error('trailing input');
  return fields;
}

// Walk the requested selection over a value. Only the fields the client asked
// for are copied, which is why "ask for password_hash" works when the resolver
// hands over the row.
function project(value, selection) {
  if (value == null) return null;
  if (Array.isArray(value)) return value.map((item) => project(item, selection));
  const out = {};
  for (const field of selection) {
    const child = value[field.name];
    if (child === undefined) continue;
    out[field.name] = field.children.length ? project(child, field.children) : child;
  }
  return out;
}

module.exports = function register(router, { db, lab }) {
  router.post('/graphql', (ctx) => {
    const source = String(ctx.body.query || '');
    if (!ctx.user) return json(ctx.res, 401, { errors: [{ message: 'login required' }] });
    const mode = lab.mode('s12', ctx.req);

    let selection;
    try {
      selection = parse(source);
    } catch (err) {
      return json(ctx.res, 400, { errors: [{ message: 'parse error: ' + err.message }] });
    }

    // Fixed: the fields a client may see, per type. Anything else is not there.
    const PUBLIC_USER_FIELDS = ['id', 'email', 'role'];
    const shape = (row) => {
      if (mode === 'fixed') {
        const out = {};
        for (const key of PUBLIC_USER_FIELDS) out[key] = row[key];
        return out;
      }
      return row;   // VULNERABLE: the whole row, password hash included
    };

    // Introspection. The vulnerable build answers __schema, which is what a GraphQL endpoint does by
    // default and what a schema-discovering client relies on: every type, every field, every argument,
    // to anyone with a session. The fixed build refuses it, because the schema is the map of the API
    // and there is no reason to hand it out. Without this resolver the lab had no introspection
    // surface at all, and the class could not be decided here.
    if (/__schema/.test(source)) {
      if (mode === 'fixed') {
        return json(ctx.res, 200, { errors: [{ message: 'introspection is disabled' }], build: mode });
      }
      return json(ctx.res, 200, {
        data: { __schema: { types: [
          { name: 'User', fields: [{ name: 'id' }, { name: 'email' }, { name: 'role' },
                                   { name: 'password_hash' }, { name: 'mfa_secret' }] },
          { name: 'Order', fields: [{ name: 'id' }, { name: 'user_id' }, { name: 'status' }] },
          { name: 'Product', fields: [{ name: 'id' }, { name: 'name' }, { name: 'price_cents' }] }
        ] } }, build: mode });
    }

    const resolvers = {
      viewer: () => shape(db.prepare('SELECT * FROM users WHERE id = ?').get(ctx.user.id)),
      user: ({ id }) => {
        if (mode === 'fixed' && Number(id) !== ctx.user.id) return null;   // "is this you"
        return shape(db.prepare('SELECT * FROM users WHERE id = ?').get(Number(id)));
      },
      product: ({ id }) => db.prepare('SELECT * FROM products WHERE id = ?').get(Number(id)),
      orders: () => db.prepare('SELECT * FROM orders WHERE user_id = ?').all(ctx.user.id)
    };

    const data = {};
    const errors = [];
    for (const field of selection) {
      const resolver = resolvers[field.name];
      if (!resolver) { errors.push({ message: `unknown field ${field.name}` }); continue; }
      try {
        const value = resolver(field.args);
        data[field.name] = field.children.length ? project(value, field.children) : value;
      } catch (err) {
        errors.push({ message: err.message });
      }
    }
    json(ctx.res, 200, { data, ...(errors.length ? { errors } : {}), build: mode });
  });

  router.get('/graphql', (ctx) => {
    const query = String(ctx.query.get('query') || '');
    if (!query) return json(ctx.res, 200, { note: 'POST { "query": "{ product(id: 1) { name } }" } with a session cookie' });
    ctx.body = { query };
    return router.match('POST', '/graphql').handler(ctx);
  });
};

module.exports.parse = parse;
module.exports.project = project;

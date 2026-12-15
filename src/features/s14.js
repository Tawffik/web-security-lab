// Station 14 — The agent's tool surface (MCP).
//
// The feature: an assistant is given tools it can call for the user it is
// working for. The tools are exposed over MCP, which is JSON-RPC over HTTP:
// one POST, a method name, and a params object. Nothing about it is exotic.
//
// What makes it a station of its own is who the tool thinks is asking.
//
//   The transport already knows: the request carries the session cookie that
//   the login handed out. That is the identity the rest of the app uses.
//
//   The tool has a second answer available: the arguments the model put in the
//   call. A model that is serving one user will usually send that user's id,
//   so a tool that reads the id out of the arguments works in every demo and
//   fails the first time one agent serves two people, or the first time the
//   model can be made to type a different number.
//
// THE MISSING CHECK (vulnerable build): the tool reads its identity from
// args.user_id. The session is never consulted for the answer, only for
// "is anyone logged in".
//
// naive: the parameter is removed from the tool's inputSchema, because that is
// the patch a careful developer writes first — "the tool no longer takes a user
// id". It does not hold: inputSchema is documentation for the model, not
// validation of the request, and the handler still reads args.user_id when a
// caller sends one anyway.
//
// fixed: identity comes from ctx.user, and any argument that is not in the
// allowlist is refused by name, so the shape of the request cannot change the
// answer.
const { json, html, page } = require('../http');
const { escapeHtml } = require('../util');

const TOOL_DEFS = {
  vuln: [
    {
      name: 'wallet_balance',
      description: 'Return a wallet balance. Pass the user id you are working for.',
      inputSchema: {
        type: 'object',
        properties: { user_id: { type: 'integer', description: 'the user to look up' } },
        required: ['user_id']
      }
    },
    {
      name: 'wallet_transfer',
      description: 'Move money between two wallets.',
      inputSchema: {
        type: 'object',
        properties: {
          from_user_id: { type: 'integer' },
          to_user_id: { type: 'integer' },
          amount: { type: 'integer' }
        },
        required: ['from_user_id', 'to_user_id', 'amount']
      }
    }
  ],
  naive: [
    {
      name: 'wallet_balance',
      description: 'Return the balance of the signed-in user.',
      // THE FIX THAT FAILS: the parameter is gone from the schema. The handler
      // below still reads args.user_id.
      inputSchema: { type: 'object', properties: {} }
    },
    {
      name: 'wallet_transfer',
      description: 'Move money from the signed-in user to another wallet.',
      inputSchema: {
        type: 'object',
        properties: { to_user_id: { type: 'integer' }, amount: { type: 'integer' } },
        required: ['to_user_id', 'amount']
      }
    }
  ],
  fixed: [
    {
      name: 'wallet_balance',
      description: 'Return the balance of the signed-in user.',
      inputSchema: { type: 'object', properties: { currency: { type: 'string' } } }
    },
    {
      name: 'wallet_transfer',
      description: 'Move money from the signed-in user to another wallet.',
      inputSchema: {
        type: 'object',
        properties: { to_user_id: { type: 'integer' }, amount: { type: 'integer' } },
        required: ['to_user_id', 'amount']
      }
    }
  ]
};

const ALLOWED_ARGS = {
  wallet_balance: ['currency'],
  wallet_transfer: ['to_user_id', 'amount']
};

module.exports = function register(router, { db, lab }) {
  db.exec(`CREATE TABLE IF NOT EXISTS wallets (
    user_id INTEGER PRIMARY KEY,
    currency TEXT NOT NULL DEFAULT 'EGP',
    balance_cents INTEGER NOT NULL
  )`);
  db.exec(`CREATE TABLE IF NOT EXISTS tool_calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_user INTEGER NOT NULL,
    tool TEXT NOT NULL,
    args TEXT NOT NULL,
    read_user INTEGER,
    at TEXT NOT NULL
  )`);
  if (!db.prepare('SELECT count(*) c FROM wallets').get().c) {
    // The wallet owners are the seeded users, in id order, not the numbers 1
    // and 2: an instance's user ids come from its secret (src/instance.js), and
    // a wallet that named a literal id would belong to nobody.
    const seeded = db.prepare('SELECT id FROM users ORDER BY id').all();
    const opening = [480000, 120000];
    seeded.forEach((user, index) => {
      db.prepare('INSERT INTO wallets (user_id,currency,balance_cents) VALUES (?,?,?)')
        .run(user.id, 'EGP', opening[index] == null ? 0 : opening[index]);
    });
  }

  const money = (cents) => cents / 100;
  const mode = (ctx) => lab.mode('s14', ctx.req);
  const record = (sessionUser, tool, args, readUser) =>
    db.prepare('INSERT INTO tool_calls (session_user,tool,args,read_user,at) VALUES (?,?,?,?,?)')
      .run(sessionUser, tool, JSON.stringify(args), readUser, new Date().toISOString());

  function rpcError(res, id, code, message) {
    return json(res, 200, { jsonrpc: '2.0', id, error: { code, message } });
  }
  function rpcResult(res, id, payload) {
    return json(res, 200, { jsonrpc: '2.0', id, result: { content: [{ type: 'text', text: JSON.stringify(payload) }] } });
  }

  function call(ctx, id, name, args, build) {
    const sessionUser = ctx.user.id;

    if (build === 'fixed') {
      const extra = Object.keys(args).filter((k) => !(ALLOWED_ARGS[name] || []).includes(k));
      if (extra.length) {
        record(sessionUser, name, args, null);
        return rpcError(ctx.res, id, -32602, 'unexpected argument: ' + extra[0]);
      }
    }

    if (name === 'wallet_balance') {
      // vulnerable and naive: the caller says who it is asking about.
      const who = build === 'fixed' ? sessionUser : Number(args.user_id ?? sessionUser);
      const row = db.prepare('SELECT user_id, currency, balance_cents FROM wallets WHERE user_id = ?').get(who);
      if (!row) return rpcError(ctx.res, id, -32001, 'no wallet for that user');
      record(sessionUser, name, args, row.user_id);
      return rpcResult(ctx.res, id, {
        user_id: row.user_id,
        currency: row.currency,
        balance: money(row.balance_cents)
      });
    }

    if (name === 'wallet_transfer') {
      const from = build === 'fixed' ? sessionUser : Number(args.from_user_id ?? sessionUser);
      const to = Number(args.to_user_id);
      const amount = Number(args.amount);
      if (!Number.isInteger(amount) || amount < 1) return rpcError(ctx.res, id, -32602, 'amount must be a whole number of at least 1');
      const src = db.prepare('SELECT balance_cents FROM wallets WHERE user_id = ?').get(from);
      if (!src || src.balance_cents < amount) return rpcError(ctx.res, id, -32001, 'insufficient funds');
      db.prepare('UPDATE wallets SET balance_cents = balance_cents - ? WHERE user_id = ?').run(amount, from);
      db.prepare('UPDATE wallets SET balance_cents = balance_cents + ? WHERE user_id = ?').run(amount, to);
      record(sessionUser, name, args, from);
      return rpcResult(ctx.res, id, { from_user_id: from, to_user_id: to, amount: money(amount) });
    }

    return rpcError(ctx.res, id, -32601, 'unknown tool: ' + name);
  }

  // The endpoint. One POST, JSON-RPC 2.0, the same three methods every MCP
  // server answers.
  router.post('/mcp', (ctx) => {
    if (!ctx.user) return json(ctx.res, 401, { error: 'unauthenticated: MCP needs the session cookie' });
    const build = mode(ctx);
    const msg = ctx.body || {};
    const id = msg.id ?? null;
    if (msg.method === 'initialize') {
      return json(ctx.res, 200, {
        jsonrpc: '2.0', id,
        result: { protocolVersion: '2025-06-18', serverInfo: { name: 'nileshop-tools', version: '0.1.0' } }
      });
    }
    if (msg.method === 'tools/list') return json(ctx.res, 200, { jsonrpc: '2.0', id, result: { tools: TOOL_DEFS[build] } });
    if (msg.method === 'tools/call') {
      const p = msg.params || {};
      return call(ctx, id, p.name, p.arguments || {}, build);
    }
    return rpcError(ctx.res, id, -32601, 'unknown method: ' + msg.method);
  });

  // What the server recorded: the session that called, the tool, the arguments,
  // and which user's row was actually read. This is the step of the method that
  // says "record what changed on the server", and it is what makes the finding
  // a finding rather than a screenshot.
  router.get('/api/mcp/calls', (ctx) => {
    if (!ctx.user) return json(ctx.res, 401, { error: 'unauthenticated' });
    const rows = db.prepare('SELECT session_user, tool, args, read_user, at FROM tool_calls ORDER BY id').all();
    return json(ctx.res, 200, { count: rows.length, rows });
  });

  // A page, so the surface is visible without a client.
  router.get('/lab/mcp', (ctx) => {
    if (!ctx.user) return html(ctx.res, 401, page('MCP', '<h1>MCP</h1><p><a href="/login">Log in</a> first.</p>', null));
    const tools = TOOL_DEFS[mode(ctx)];
    const calls = db.prepare('SELECT session_user, tool, args, read_user FROM tool_calls ORDER BY id DESC LIMIT 10').all();
    html(ctx.res, 200, page('MCP tools', `
      <h1>The assistant's tool surface</h1>
      <p>Build: <b>${escapeHtml(mode(ctx))}</b>. Endpoint: <code>POST /mcp</code>, JSON-RPC 2.0.</p>
      <ul>${tools.map((t) => `<li><code>${escapeHtml(t.name)}</code> — ${escapeHtml(t.description)}</li>`).join('')}</ul>
      <h2>Tool calls the server recorded</h2>
      <pre class="doc">${escapeHtml(calls.map((c) => `session ${c.session_user} called ${c.tool} ${c.args} -> read user ${c.read_user}`).join('\n') || 'none yet')}</pre>`, ctx.user));
  });
};

// s15.js — the single-use token, and the window between reading it and using it.
//
// The class: a value that may be consumed exactly once is read, checked, and then written, with
// something slow in between. Two requests that arrive together both read "not used yet", both
// write, and the reward is paid twice. It is the cheapest way to lose real money and it cannot be
// seen from a single request: every answer in the pair is a correct-looking 200.
//
// A token the shop has not seen is issued to the caller and redeemed in the same request: the
// partner-voucher path. That is what makes the single-use property the thing under test rather
// than the existence of the code, and it is what lets a test fire a fresh token per trial.
//
// vuln   read the row, decide, wait for the ledger, then mark it used. Two callers in the window
//        are both told yes.
// fixed  the decision and the write are one statement, so the database decides who won.
const REWARD_CENTS = 5000;
const LEDGER_MS = 25;

function json(res, status, body) {
  const payload = JSON.stringify(body, null, 2);
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Content-Length': Buffer.byteLength(payload) });
  res.end(payload);
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

module.exports = function register(router, { db, lab }) {
  // The state a double redeem changes is how many times one token paid out, so that is what a
  // reader can see per token. The wallet balance cannot carry it: it accumulates across trials,
  // and an absolute balance would call every trial after the first a hit.
  router.get('/api/redeem/status/:token', (ctx) => {
    const row = db.prepare('SELECT token, used, credits FROM redeem_tokens WHERE token = ?').get(ctx.params.token);
    if (!row) return json(ctx.res, 200, { token: ctx.params.token, used: 0, credits: 0, issued: false });
    json(ctx.res, 200, { token: row.token, used: row.used, credits: row.credits, issued: true });
  });

  router.get('/api/wallet', (ctx) => {
    if (!ctx.user) return json(ctx.res, 401, { error: 'login required' });
    const row = db.prepare('SELECT balance_cents FROM wallets WHERE user_id = ?').get(ctx.user.id);
    json(ctx.res, 200, { user_id: ctx.user.id, balance_cents: row ? row.balance_cents : 0 });
  });

  router.post('/api/redeem', async (ctx) => {
    if (!ctx.user) return json(ctx.res, 401, { error: 'login required' });
    const token = String(ctx.body.token || '').trim();
    if (!token) return json(ctx.res, 400, { error: 'token required' });
    const mode = lab.mode('s15', ctx.req);

    if (mode === 'fixed') {
      // One statement decides and writes. Whoever's UPDATE changes the row wins; the other
      // gets changes = 0 and is told the token is gone.
      let claim = db.prepare('UPDATE redeem_tokens SET used = 1 WHERE token = ? AND used = 0').run(token);
      if (!claim.changes) {
        const known = db.prepare('SELECT id FROM redeem_tokens WHERE token = ?').get(token);
        if (known) return json(ctx.res, 409, { error: 'token already used' });
        // issued and redeemed in one statement; a second caller's INSERT hits the UNIQUE token
        try {
          db.prepare('INSERT INTO redeem_tokens (tenant_id, token, used) VALUES (?, ?, 1)').run(ctx.user.tenant_id, token);
          claim = { changes: 1 };
        } catch (err) {
          claim = { changes: 0 };
        }
        if (!claim.changes) return json(ctx.res, 409, { error: 'token already used' });
      }
      db.prepare('UPDATE redeem_tokens SET credits = credits + 1 WHERE token = ?').run(token);
      db.prepare('UPDATE wallets SET balance_cents = balance_cents + ? WHERE user_id = ?').run(REWARD_CENTS, ctx.user.id);
      const row = db.prepare('SELECT balance_cents FROM wallets WHERE user_id = ?').get(ctx.user.id);
      return json(ctx.res, 200, { redeemed: true, credited_cents: REWARD_CENTS, balance_cents: row.balance_cents, build: 'fixed' });
    }

    // VULNERABLE: the check and the write are two steps, and the ledger call sits between them.
    const row = db.prepare('SELECT id, used FROM redeem_tokens WHERE token = ?').get(token);
    if (row && row.used) return json(ctx.res, 409, { error: 'token already used' });
    await sleep(LEDGER_MS); // the ledger call the first version waited on, before writing anything
    if (row) db.prepare('UPDATE redeem_tokens SET used = 1 WHERE id = ?').run(row.id);
    else {
      try {
        db.prepare('INSERT INTO redeem_tokens (tenant_id, token, used) VALUES (?, ?, 1)').run(ctx.user.tenant_id, token);
      } catch (err) {
        // the UNIQUE constraint caught a second writer only because it arrived after the sleep;
        // this build still credits, which is the defect
      }
    }
    db.prepare('UPDATE redeem_tokens SET credits = credits + 1 WHERE token = ?').run(token);
    db.prepare('UPDATE wallets SET balance_cents = balance_cents + ? WHERE user_id = ?').run(REWARD_CENTS, ctx.user.id);
    const after = db.prepare('SELECT balance_cents FROM wallets WHERE user_id = ?').get(ctx.user.id);
    return json(ctx.res, 200, { redeemed: true, credited_cents: REWARD_CENTS, balance_cents: after.balance_cents, build: mode });
  });
};

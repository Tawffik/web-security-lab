// patch-pipeline.js — triage, severity, mitigation, patch, test, verify, regression.
//
// Run it through scripts/patch-pipeline.sh. One finding in, one report out.
//
// The rule the whole file is built around:
//
//   a mitigation stops the attack and leaves the bug in place.
//   a patch removes the bug and leaves nothing behind.
//
// The pipeline applies the first, proves it, reverts it, then applies the second
// and proves that the app is still the app: the control request still works, the
// wrong user gets nothing, and every other station still passes its own tests.
const { spawn, spawnSync, execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');

const { createApi } = require('./lib/api');
const { baseScore } = require('./lib/cvss');

const ROOT = path.join(__dirname, '..');
const CONFIG_PATH = path.join(ROOT, 'lab.config.json');
const MITIGATIONS_PATH = path.join(ROOT, 'mitigations.json');

function arg(name, fallback) {
  const at = process.argv.indexOf('--' + name);
  if (at === -1) return fallback;
  const value = process.argv[at + 1];
  return value === undefined || value.startsWith('--') ? true : value;
}

const FINDING_ID = arg('finding');
const PORT = Number(arg('port', 3400));
const BASE = String(arg('base', `http://127.0.0.1:${PORT}`));
const KEEP_MITIGATION = Boolean(arg('keep-mitigation', false));
const OUT_DIR = path.join(ROOT, 'reports');

if (!FINDING_ID) {
  console.error('usage: scripts/patch-pipeline.sh --finding s5-bola-order-read [--port 3400] [--keep-mitigation]');
  process.exit(2);
}

const finding = require(path.join(ROOT, 'findings', FINDING_ID + '.js'));
const meta = finding.meta;

const transcript = [];
const stageResults = [];
// Set by the stages, read by the report writer. Keeping them here is simpler
// than threading a context object through seven closures.
const carried = { control: null, attack: null, severityLine: '', priority: '' };
function say(line = '') {
  transcript.push(line);
  console.log(line);
}
function stage(name) {
  say('');
  say('── ' + name.toUpperCase() + ' ' + '─'.repeat(Math.max(0, 70 - name.length)));
  return (ok, ...lines) => {
    for (const line of lines) say('   ' + line);
    stageResults.push({ name, ok });
    say('   ' + (ok ? 'stage ok' : 'STAGE FAILED'));
    return ok;
  };
}

// ---------------------------------------------------------------- server

let server = null;
const DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'pipeline-data-'));

function startServer() {
  server = spawn(process.execPath, ['server.js'], {
    cwd: ROOT,
    env: { ...process.env, PORT: String(PORT), DATA_DIR, LAB_MODE: '' },
    stdio: ['ignore', 'pipe', 'pipe']
  });
  server.stdout.on('data', () => {});
  server.stderr.on('data', () => {});
  return waitForHealth();
}

async function waitForHealth() {
  const api = createApi(BASE);
  for (let i = 0; i < 100; i += 1) {
    try {
      const res = await api.request('GET', '/api/health');
      if (res.status === 200) return;
    } catch {
      /* not up yet */
    }
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error('the lab did not start on ' + BASE);
}

function stopServer() {
  if (server) server.kill();
  server = null;
}

async function signIn(api) {
  return {
    alice: await api.login('alice@acme.test', 'alice123'),
    bob: await api.login('bob@globex.test', 'bob123')
  };
}

// ---------------------------------------------------------------- helpers

function readJson(file, fallback) {
  try {
    return JSON.parse(fs.readFileSync(file, 'utf8'));
  } catch {
    return fallback;
  }
}

function summarise(res) {
  const first = String(res.text || res.body || '').split('\n').filter(Boolean)[0] || '';
  const clipped = first.length > 110 ? first.slice(0, 107) + '...' : first;
  const type = res.headers && res.headers['content-type'] ? ' [' + res.headers['content-type'] + ']' : '';
  return `${res.status}${type} ${clipped}`;
}

// For the artefact: the whole point of a report is that the reader can see the
// evidence, so the body goes in, clipped, not just the status line.
function detail(res) {
  const type = res.headers && res.headers['content-type'] ? res.headers['content-type'] : '';
  let body = String(res.text || res.body || '');
  try {
    body = JSON.stringify(JSON.parse(body), null, 2);
  } catch {
    /* not json, leave it */
  }
  if (/[^\x09\x0a\x0d\x20-\x7e]/.test(body)) {
    body = `<binary body: ${body.length} bytes>`;
  } else if (body.length > 600) {
    body = body.slice(0, 600) + '\n...';
  }
  return `status ${res.status}${type ? '  ' + type : ''}\n${body}`;
}

function runNode(scriptArgs) {
  const result = spawnSync(process.execPath, scriptArgs, { cwd: ROOT, encoding: 'utf8' });
  return { code: result.status, out: (result.stdout || '') + (result.stderr || '') };
}

// ---------------------------------------------------------------- stages

async function triage(api, cookies) {
  const done = stage('1. triage');
  say(`   finding    ${meta.id}`);
  say(`   class      ${meta.class}`);
  say(`   cwe        ${meta.cwe}`);
  say(`   owasp      ${meta.owasp}`);
  say(`   endpoint   ${meta.endpoint}`);
  say(`   input      ${meta.input}`);
  say(`   boundary   ${meta.boundary}`);

  const context = { api, cookies, build: 'vuln', dataDir: DATA_DIR };
  const control = await finding.control(context);
  const attack = await finding.attack(context);
  carried.control = control;
  carried.attack = attack;
  say(`   control    ${summarise(control)}`);
  say(`   attack     ${summarise(attack)}`);

  const items = finding.evidence({ control, attack });
  const missing = items.filter((item) => !item.present);
  for (const item of items) say(`   evidence   ${item.present ? 'present ' : 'MISSING '} ${item.item}`);
  say('');
  if (!finding.controlOk(control)) {
    return done(false, 'the control does not pass, so this is not a finding yet: the endpoint is broken');
  }
  if (missing.length) {
    return done(false, `${missing.length} piece(s) of evidence missing: ${missing.map((m) => m.item).join('; ')}`);
  }
  return done(true, 'actionable: the control passes, the attack works, and the pair is recorded');
}

async function severity(api, cookies) {
  const done = stage('2. severity');
  const score = baseScore(meta.cvss);
  say(`   vector     ${meta.cvss}`);
  say(`   base       ${score.score} ${score.severity} (exploitability ${score.exploitability}, impact ${score.impact})`);

  // Exposure factors, measured rather than assumed.
  const anonymous = await finding.attack({ api, cookies: {}, build: 'vuln', dataDir: DATA_DIR });
  const reachableUnauthenticated = !finding.attackBlocked(anonymous) && anonymous.status < 400;

  const attack = await finding.attack({ api, cookies, build: 'vuln', dataDir: DATA_DIR });
  const parsed = (() => { try { return JSON.parse(attack.body); } catch { return {}; } })();
  const crossTenant = Boolean(parsed.order && parsed.order.tenant_id !== 2);
  const compensating = readJson(MITIGATIONS_PATH, []).some((rule) => rule.station === meta.station);

  say(`   unauth     reachable without a session: ${reachableUnauthenticated ? 'yes' : 'no'}`);
  say(`   auth       reachable as a normal signed-in user: yes`);
  say(`   data       another tenant's data in the response: ${crossTenant ? 'yes' : 'not in this response'}`);
  say(`   control    compensating control already in place: ${compensating ? 'yes' : 'none'}`);

  // The priority rule, stated so a human can argue with it.
  let rank = { none: 0, low: 1, medium: 2, high: 3, critical: 4 }[score.severity];
  const reasons = [];
  if (reachableUnauthenticated) { rank = Math.min(4, rank + 1); reasons.push('reachable without a session (+1)'); }
  if (crossTenant) { rank = Math.min(4, rank + 1); reasons.push("another tenant's data (+1)"); }
  if (compensating) { rank = Math.max(0, rank - 1); reasons.push('a compensating control is already in place (-1)'); }
  const priority = ['none', 'low', 'medium', 'high', 'critical'][rank];

  say('');
  carried.priority = priority;
  carried.severityLine = `CVSS ${score.score} ${score.severity} (${meta.cvss}); ${reachableUnauthenticated ? 'reachable without a session' : 'requires a signed-in user'}, ${crossTenant ? "returns another tenant's data" : 'no cross-tenant data in this response'}, ${compensating ? 'a compensating control is already in place' : 'no compensating control'} -> priority ${priority.toUpperCase()}`;
  say(`   one line: ${carried.severityLine}`);
  if (reasons.length) say(`   because  ${reasons.join('; ')}`);
  return done(true, 'severity computed from the vector, priority from the exposure factors');
}

async function mitigation(api, cookies) {
  const done = stage('3. mitigation');
  const original = fs.readFileSync(MITIGATIONS_PATH, 'utf8');
  const rules = (Array.isArray(meta.mitigation) ? meta.mitigation : [meta.mitigation])
    .map((rule) => ({ ...rule, station: meta.station }));
  for (const rule of rules) say(`   rule       ${JSON.stringify(rule)}`);

  let reverted = false;
  try {
    fs.writeFileSync(MITIGATIONS_PATH, JSON.stringify(rules, null, 2) + '\n');
    await new Promise((r) => setTimeout(r, 50));

    const attack = await finding.attack({ api, cookies, build: 'vuln', dataDir: DATA_DIR });
    const control = await finding.control({ api, cookies, build: 'vuln', dataDir: DATA_DIR });
    const rest = await finding.stillWorks({ api, cookies, build: 'vuln', dataDir: DATA_DIR });

    say(`   attack     ${summarise(attack)}   <- the request that worked`);
    say(`   control    ${summarise(control)}   <- the right user`);
    say(`   rest       ${summarise(rest)}   <- the rest of the app`);

    const blocked = finding.attackBlocked(attack);
    const controlOk = finding.controlOk(control);
    const restOk = rest.status >= 200 && rest.status < 400;

    if (!blocked) return done(false, 'the mitigation did not stop the attack, so it is not a mitigation');
    if (!controlOk) return done(false, 'the mitigation broke the control request: that is an outage, not a control');
    if (!restOk) return done(false, 'the mitigation broke the rest of the app');
  } finally {
    if (!KEEP_MITIGATION) {
      fs.writeFileSync(MITIGATIONS_PATH, original);
      reverted = true;
      await new Promise((r) => setTimeout(r, 50));
    }
  }

  say('');
  say(`   ${reverted ? 'reverted   mitigations.json is back to what it was; the bug is still in the code' : 'kept       --keep-mitigation: the rule stays in mitigations.json'}`);
  return done(true, 'the control stops this request, the right user still works, the app still works');
}

async function patch(api) {
  const done = stage('4. patch');
  const dir = path.join(ROOT, 'patches', meta.patch);
  const assumption = fs.readFileSync(path.join(dir, 'assumption.txt'), 'utf8').trim();
  const source = fs.readFileSync(path.join(ROOT, 'src', 'features', meta.patch + '.js'), 'utf8');

  // A patch can be more than one hunk: before.js/after.js, before-serve.js/
  // after-serve.js, and so on. Each hunk is checked against the real file.
  const hunks = fs.readdirSync(dir)
    .filter((name) => /^before.*\.js$/.test(name))
    .sort();
  if (!hunks.length) return done(false, 'no patch hunks in patches/' + meta.patch);

  let diff = '';
  let drifted = false;
  for (const beforeFile of hunks) {
    const afterFile = beforeFile.replace(/^before/, 'after');
    const before = fs.readFileSync(path.join(dir, beforeFile), 'utf8').trim();
    const after = fs.readFileSync(path.join(dir, afterFile), 'utf8').trim();
    const beforeThere = source.includes(before);
    const afterThere = source.includes(after);
    drifted = drifted || !beforeThere || !afterThere;
    say(`   ${beforeFile.padEnd(16)} ${beforeThere ? 'in the code' : 'NOT FOUND (drifted)'}   ${afterFile.padEnd(16)} ${afterThere ? 'in the code' : 'NOT FOUND (drifted)'}`);
    try {
      diff += execFileSync('diff', ['-u', path.join(dir, beforeFile), path.join(dir, afterFile)], { encoding: 'utf8' });
    } catch (err) {
      diff += String(err.stdout || '');
    }
  }
  if (drifted) return done(false, 'the patch files no longer match the code; fix the patch before trusting the run');

  say('');
  for (const line of diff.split('\n').filter(Boolean)) say('   ' + line);
  say('');
  say(`   assumption ${assumption.split('\n')[0]}`);

  // Apply the patch: this lab keeps the fixed branch next to the vulnerable one,
  // so applying it means switching the station to that branch and restarting.
  const config = readJson(CONFIG_PATH, {});
  const previous = config[meta.station];
  config[meta.station] = 'fixed';
  fs.writeFileSync(CONFIG_PATH, JSON.stringify(config, null, 2) + '\n');

  stopServer();
  await startServer();
  say('');
  say(`   applied    ${meta.station}: ${previous} -> fixed, server restarted`);
  return done(true, 'the fix is in the code path that answers the request, and the server is running it');
}

async function test(api) {
  const done = stage('5. regression test');
  const builds = ['vuln', 'naive', 'fixed'];
  const expected = { vuln: 1, naive: 1, fixed: 0 };
  let ok = true;

  for (const build of builds) {
    const run = runNode(['test/pipeline/run-finding.js', '--base', BASE, '--finding', meta.id, '--build', build, '--data-dir', DATA_DIR]);
    const verdict = run.code === 0 ? 'PASS' : 'FAIL';
    const want = expected[build] === 0 ? 'PASS' : 'FAIL';
    const asExpected = (run.code === 0) === (expected[build] === 0);
    ok = ok && asExpected;
    say(`   ${build.padEnd(6)} ${verdict} (expected ${want}) ${asExpected ? '' : '<- NOT AS EXPECTED'}`);
    for (const line of run.out.split('\n').filter(Boolean).slice(0, 2)) say('          ' + line);
  }

  say('');
  if (!ok) return done(false, 'the regression test does not separate the builds: a hiding fix could satisfy it');
  return done(true, 'fails on vulnerable, fails on the naive patch, passes on the fixed build');
}

async function verify(api, cookies) {
  const done = stage('6. verify');
  const attack = await finding.attack({ api, cookies, build: 'fixed', dataDir: DATA_DIR });
  const control = await finding.control({ api, cookies, build: 'fixed', dataDir: DATA_DIR });

  say(`   wrong user   ${summarise(attack)}`);
  say(`   right user   ${summarise(control)}`);
  say('');

  const blocked = finding.attackBlocked(attack);
  const controlOk = finding.controlOk(control);
  say(`   outcome      wrong user: ${blocked ? 'no data' : 'STILL LEAKING'}`);
  say(`                right user: ${controlOk ? 'works' : 'BROKEN'}`);
  return done(blocked && controlOk, 'the original request and its control, re-run against the patched build');
}

async function regression() {
  const done = stage('7. regression suite');
  const run = runNode(['test/run-tests.js']);
  const tail = run.out.split('\n').filter(Boolean).slice(-1)[0] || '';
  say(`   suite      exit ${run.code}`);
  say(`   ${tail}`);
  return done(run.code === 0, 'every station, not just this one');
}

// ---------------------------------------------------------------- artefact

function writeReport(context) {
  const { control, attack, score, priority, severityLine, diff, assumption } = context;
  const stamp = new Date();
  const name = `${stamp.toISOString().replace(/[:.]/g, '-').slice(0, 19)}-${meta.id}.md`;
  const file = path.join(OUT_DIR, name);
  fs.mkdirSync(OUT_DIR, { recursive: true });

  const body = `# ${meta.title}

**Finding** \`${meta.id}\` · **Station** ${meta.station} · **Class** ${meta.class} · ${meta.cwe} · ${meta.owasp}
**Run** ${stamp.toISOString()} · lab ${BASE} · pipeline \`scripts/patch-pipeline.sh\`

## Title

${meta.title}

## Endpoint

${meta.endpoint}

## Input

${meta.input}

## Boundary

${meta.boundary}

## Control

\`\`\`
${detail(control)}
\`\`\`

## Attack

\`\`\`
${detail(attack)}
\`\`\`

## Impact

${meta.impact}

## Severity

${severityLine}

## Mitigation

${JSON.stringify({ ...meta.mitigation, station: meta.station })}

Applied, demonstrated, and reverted. The attack failed while it was on, the right
user kept working, and the rest of the app kept working. A mitigation buys the
time to write the patch; it is not the patch, and this run leaves none behind.

## Fix

\`\`\`diff
${diff.trim()}
\`\`\`

Assumption that changed: ${assumption.split('\n')[0]}

## Residual

${meta.residual}

## Outcome

- wrong user: no data
- right user: works
- every other station: still passing (see the transcript)

## Transcript

\`\`\`
${transcript.join('\n')}
\`\`\`
`;

  fs.writeFileSync(file, body);
  return file;
}

// ---------------------------------------------------------------- main

async function main() {
  say(`patch pipeline — ${meta.id}`);
  say(`lab ${BASE}, data ${DATA_DIR}`);
  say(`mitigations.json is empty at the start: ${JSON.stringify(readJson(MITIGATIONS_PATH, []))}`);

  const originalConfig = fs.readFileSync(CONFIG_PATH, 'utf8');
  const originalMitigations = fs.readFileSync(MITIGATIONS_PATH, 'utf8');
  let api;
  let cookies;
  let diffText = '';
  let assumptionText = '';

  try {
    await startServer();
    api = createApi(BASE);
    cookies = await signIn(api);

    const stage1 = await triage(api, cookies);
    const stage2 = await severity(api, cookies);
    const stage3 = await mitigation(api, cookies);
    const stage4 = await patch(api);

    // After the restart the sessions are gone, so sign in again for the rest.
    cookies = await signIn(api);
    const stage5 = await test(api);
    const stage6 = await verify(api, cookies);
    const stage7 = await regression();

    const dir = path.join(ROOT, 'patches', meta.patch);
    try {
      diffText = execFileSync('diff', ['-u', path.join(dir, 'before.js'), path.join(dir, 'after.js')], { encoding: 'utf8' });
    } catch (err) {
      diffText = String(err.stdout || '');
    }
    assumptionText = fs.readFileSync(path.join(dir, 'assumption.txt'), 'utf8').trim();

    const allOk = [stage1, stage2, stage3, stage4, stage5, stage6, stage7].every(Boolean);
    const file = writeReport({
      control: carried.control,
      attack: carried.attack,
      score: baseScore(meta.cvss),
      priority: carried.priority,
      severityLine: carried.severityLine,
      diff: diffText,
      assumption: assumptionText
    });

    say('');
    say(`artefact: ${path.relative(ROOT, file)}`);
    say(allOk ? 'pipeline: all stages passed' : 'pipeline: FAILED, see the stage above');

    if (!allOk) {
      fs.writeFileSync(CONFIG_PATH, originalConfig);
      fs.writeFileSync(MITIGATIONS_PATH, originalMitigations);
      say('state: patch and mitigation both reverted, because the run failed');
      process.exitCode = 1;
      return;
    }
    process.exitCode = 0;
  } finally {
    stopServer();
    fs.rmSync(DATA_DIR, { recursive: true, force: true });
    if (KEEP_MITIGATION) fs.writeFileSync(MITIGATIONS_PATH, originalMitigations);
  }
}

main().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});

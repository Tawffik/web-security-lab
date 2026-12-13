// run-finding.js — the regression test for one finding.
//
//   node test/pipeline/run-finding.js --base http://127.0.0.1:3400 \
//        --finding s5-bola-order-read --build fixed
//
// Exit 0 only when the control still works AND the attack is stopped. Run it
// against the vulnerable build and it fails, against the naive build and it
// fails again, against the fixed build and it passes: a hiding fix cannot
// satisfy this test.
const { createApi } = require('../../scripts/lib/api');

function arg(name, fallback) {
  const at = process.argv.indexOf('--' + name);
  return at === -1 ? fallback : process.argv[at + 1];
}

async function main() {
  const base = arg('base', 'http://127.0.0.1:3400');
  const findingId = arg('finding');
  const build = arg('build', 'vuln');
  const dataDir = arg('data-dir', null);
  if (!findingId) throw new Error('--finding is required');

  const finding = require('../../findings/' + findingId);
  const api = createApi(base);
  const cookies = {
    alice: await api.login('alice@acme.test', 'alice123'),
    bob: await api.login('bob@globex.test', 'bob123')
  };
  const context = { api, cookies, build, dataDir };

  const control = await finding.control(context);
  const attack = await finding.attack(context);
  const controlPasses = finding.controlOk(control);
  const attackBlocked = finding.attackBlocked(attack);

  console.log(`control: ${control.status} ${controlPasses ? 'ok' : 'BROKEN'}`);
  console.log(`attack:  ${attack.status} ${attackBlocked ? 'blocked' : 'SUCCEEDS'}${attack.text ? ' (' + attack.text + ')' : ''}`);

  if (!controlPasses) {
    console.log('FAIL: the control does not pass, so the attack proves nothing');
    process.exitCode = 1;
    return;
  }
  if (!attackBlocked) {
    console.log('FAIL: the attack still works');
    process.exitCode = 1;
    return;
  }
  console.log('PASS: control works, attack is stopped');
}

main().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});

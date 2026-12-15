#!/usr/bin/env node
// check-build-stamp.js — the stamp in BUILD has to be a commit this history has.
//
// A chip that reads like a reference and resolves to nothing is worse than no
// chip: two consumers compared against one for months. This keeps BUILD to a real
// commit, and to one that is an ancestor of HEAD (a build this tree is built on),
// so it cannot be edited to a value nobody can resolve.
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const root = path.join(__dirname, '..');
const stampFile = path.join(root, 'BUILD');

function git(...args) {
  return spawnSync('git', ['-C', root, ...args], { encoding: 'utf8' });
}

let stamp;
try {
  stamp = fs.readFileSync(stampFile, 'utf8').trim();
} catch {
  console.log('FAIL BUILD: no BUILD file. The build of record has to be a file, not a chip in prose.');
  process.exit(1);
}
if (!/^[0-9a-f]{7,40}$/.test(stamp)) {
  console.log(`FAIL BUILD: "${stamp}" is not a commit id.`);
  process.exit(1);
}
const exists = git('cat-file', '-e', `${stamp}^{commit}`);
if (exists.status !== 0) {
  console.log(`FAIL BUILD: ${stamp} is not a commit in this history. A stamp that resolves to nothing is a label, not a reference.`);
  process.exit(1);
}
const ancestor = git('merge-base', '--is-ancestor', stamp, 'HEAD');
if (ancestor.status !== 0) {
  console.log(`FAIL BUILD: ${stamp} is not an ancestor of HEAD, so it is not the build this tree is built on.`);
  process.exit(1);
}
const head = git('rev-parse', '--short', 'HEAD').stdout.trim();
console.log(`ok   BUILD: ${stamp.slice(0, 12)} is a commit in this history (HEAD ${head})`);

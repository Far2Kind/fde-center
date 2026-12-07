// Validator test: real data passes, a broken copy fails and names the file and field.
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const { validateDir, FEEDS } = require('../scripts/validate.js');

const root = path.join(__dirname, '..');
let pass = 0, fail = 0;
const check = (name, ok, info) => { if (ok) { pass++; console.log('PASS ' + name); } else { fail++; console.log('FAIL ' + name + (info ? ': ' + info : '')); } };

check('real feeds match their schemas', validateDir(root).length === 0, validateDir(root).join('; '));

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'fde-'));
fs.mkdirSync(path.join(tmp, 'course'));
for (const [f] of FEEDS) fs.copyFileSync(path.join(root, f), path.join(tmp, f));

const fdc = JSON.parse(fs.readFileSync(path.join(tmp, 'fdc.json'), 'utf8'));
delete fdc.today.date;
fs.writeFileSync(path.join(tmp, 'fdc.json'), JSON.stringify(fdc));
let errs = validateDir(tmp);
check('missing field is named with its file', errs.some((e) => e.startsWith('fdc.json:') && e.includes('today') && e.includes('date')), errs.join('; '));

fs.writeFileSync(path.join(tmp, 'progress.json'), '{"updated": "x",');
errs = validateDir(tmp);
check('invalid JSON is named with its file', errs.some((e) => e.startsWith('progress.json: not valid JSON')), errs.join('; '));

const refs = JSON.parse(fs.readFileSync(path.join(tmp, 'references.json'), 'utf8'));
refs.items[0].url = 42;
fs.writeFileSync(path.join(tmp, 'references.json'), JSON.stringify(refs));
errs = validateDir(tmp);
check('wrong type is named with its field path', errs.some((e) => e.startsWith('references.json: field items.0.url')), errs.join('; '));

const r = require('child_process').spawnSync(process.execPath, [path.join(root, 'scripts/validate.js'), '--dir', tmp]);
check('CLI exits non-zero on failure', r.status === 1, 'status ' + r.status);

fs.rmSync(tmp, { recursive: true, force: true });
console.log(JSON.stringify({ suite: 'validate', pass, fail }));
process.exit(fail ? 1 : 0);

#!/usr/bin/env node
// Validate every data feed against its JSON Schema in /schemas.
// Usage: node scripts/validate.js [--dir <folder holding the feeds>]
// Prints one line per error with the file and the field path, exits 1 on any failure.
'use strict';
const fs = require('fs');
const path = require('path');
const Ajv = require('ajv');

const FEEDS = [
  ['course.json', 'course'],
  ['references.json', 'references'],
  ['fdc.json', 'fdc'],
  ['progress.json', 'progress'],
  ['course/outline.json', 'course-outline'],
];

function validateDir(dir) {
  const root = path.join(__dirname, '..');
  const ajv = new Ajv({ allErrors: true, strict: false });
  const errors = [];
  for (const [file, name] of FEEDS) {
    const schema = JSON.parse(fs.readFileSync(path.join(root, 'schemas', name + '.schema.json'), 'utf8'));
    const full = path.join(dir, file);
    let data;
    try {
      data = JSON.parse(fs.readFileSync(full, 'utf8'));
    } catch (e) {
      errors.push(file + ': not valid JSON (' + (e.code === 'ENOENT' ? 'file missing' : e.message.split('\n')[0]) + ')');
      continue;
    }
    const ok = ajv.validate(schema, data);
    if (!ok) {
      for (const er of ajv.errors.slice(0, 20)) {
        const field = (er.instancePath || '/').replace(/^\//, '').replace(/\//g, '.') || '(root)';
        const extra = er.params && er.params.missingProperty ? ' ' + er.params.missingProperty : '';
        errors.push(file + ': field ' + field + ' ' + er.message + (extra && !er.message.includes(extra.trim()) ? extra : ''));
      }
      if (ajv.errors.length > 20) errors.push(file + ': ' + (ajv.errors.length - 20) + ' more errors');
    }
  }
  return errors;
}

if (require.main === module) {
  const i = process.argv.indexOf('--dir');
  const dir = i > -1 ? path.resolve(process.argv[i + 1]) : path.join(__dirname, '..');
  const errors = validateDir(dir);
  if (errors.length) {
    errors.forEach((e) => console.error('FAIL ' + e));
    console.error(errors.length + ' schema error(s). Fix the feed or bump the schema in /schemas.');
    process.exit(1);
  }
  console.log('OK ' + FEEDS.length + ' feeds match their schemas');
}

module.exports = { validateDir, FEEDS };

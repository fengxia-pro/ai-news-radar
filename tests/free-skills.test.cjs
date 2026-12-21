'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const root = path.join(__dirname, '..');
const read = file => fs.readFileSync(path.join(root, file), 'utf8');
const page = read('free-skills/index.html');
const catalog = JSON.parse(page.match(/<script id="catalog" type="application\/json">([\s\S]*?)<\/script>/)[1]);

test('desktop and reader link to the same free skills page and share the navigation stylesheet', () => {
  const desktop = read('index.html'), reader = read('app/index.html');
  assert.match(desktop, /href="\.\/free-skills\/index\.html"/);
  assert.match(reader, /href="\.\.\/free-skills\/index\.html\?view=mobile"/);
  const style = desktop.match(/assets\/resource-nav\.css\?v=[\w-]+/)[0];
  assert.ok(reader.includes(style) && read('app/sw.js').includes(style));
  assert.doesNotMatch(page, /<form\b|<input\b|\sdownload\b/);
  assert.match(page, /id="downloads"[^>]*hidden/);
});

test('every free download has instructions, a local package and a unique filename', () => {
  const files = path.join(root, 'free-skills', 'files');
  const names = new Set();
  assert.ok(Array.isArray(catalog));
  for (const skill of catalog) {
    for (const field of ['name', 'purpose', 'tool', 'usage', 'date', 'version', 'file']) {
      assert.ok(typeof skill[field] === 'string' && skill[field].trim(), field);
    }
    assert.match(skill.file, /^[a-z0-9][a-z0-9._-]*\.(zip|skill)$/i);
    assert.match(skill.date, /^\d{4}-\d\d-\d\d$/);
    assert.ok(!names.has(skill.file.toLowerCase()));
    names.add(skill.file.toLowerCase());
    const file = fs.lstatSync(path.join(files, skill.file));
    assert.ok(file.isFile() && file.size > 0);
  }
  const present = fs.existsSync(files) ? fs.readdirSync(files) : [];
  assert.deepEqual(present.sort(), catalog.map(item => item.file).sort());
});

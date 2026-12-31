import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { app } from '../src/server.js';

// Just enough of a page to run public/app.js against the real server.
const stub = () => {
  const on = {};
  const attrs = {};
  return {
    value: '', checked: false, selectedIndex: 0, textContent: '', hidden: false, disabled: false,
    style: {}, classList: { toggle() {} }, attrs,
    append() {}, replaceChildren() {}, scrollIntoView() {},
    setAttribute: (k, v) => { attrs[k] = String(v); },
    removeAttribute: (k) => { delete attrs[k]; },
    addEventListener: (type, fn) => { on[type] = fn; },
    click: () => on.click(),
  };
};

const nodes = new Map();
const $ = (s) => {
  if (!nodes.has(s)) nodes.set(s, stub());
  return nodes.get(s);
};
const fields = new Map();
$('#rules').elements = new Proxy([], { get: (list, key) => (typeof key === 'string' && key.includes('.') ? fields.get(key) ?? fields.set(key, stub()).get(key) : Reflect.get(list, key)) });

let server;
before(async () => {
  server = app().listen(0);
  await new Promise((r) => server.once('listening', r));
  const base = `http://127.0.0.1:${server.address().port}`;
  const http = globalThis.fetch;
  let cookie = '';
  globalThis.fetch = async (path, init = {}) => {
    const res = await http(base + path, { ...init, headers: { ...init.headers, cookie } });
    cookie = res.headers.get('set-cookie')?.split(';')[0] ?? cookie;
    return res;
  };
  globalThis.document = { querySelector: $, querySelectorAll: () => [], createElement: stub };
  await import('../public/app.js');
});
after(() => server.close());

const proofOpen = () => $('#proof').attrs.href === '/api/proof';
const closeRequest = async () => {
  for (let i = 0; i < 6 && !/Closed/.test($('#del-go').textContent); i++) await $('#del-go').click();
};

test('the proof paper can be pressed only while the request is closed', async () => {
  const html = await readFile(new URL('../public/index.html', import.meta.url), 'utf8');
  assert.doesNotMatch(html.match(/<a id="proof"[^>]*>/)[0], /href/);
  for (const undo of ['#del-new', '#reset']) {
    assert.equal(proofOpen(), false);
    assert.match($('#proof').textContent, /ready when every system has proved it/);
    await closeRequest();
    assert.equal(proofOpen(), true);
    assert.equal($('#proof').textContent, 'Download the proof paper');
    await $(undo).click();
  }
  assert.equal(proofOpen(), false);
});

test('reset puts the change and its checkbox back as on a first visit', async () => {
  $('#change').selectedIndex = 2;
  $('#keep').checked = true;
  await $('#reset').click();
  assert.equal($('#change').selectedIndex, 0);
  assert.equal($('#keep').checked, false);
});

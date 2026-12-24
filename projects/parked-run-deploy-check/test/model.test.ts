import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';
import { problem, writer } from '../src/model';

const input = { prompt: 'Write.', with: { name: 'Theo', amount: '$62.00' }, must_include: ['$62.00'], fallback: 'Hi Theo, $62.00 is on its way.' };
let answer = '';
const server = createServer((_, res) => {
  if (answer === 'broken') { res.statusCode = 500; res.end('no'); return; }
  res.end(JSON.stringify({ choices: [{ message: { content: answer } }], usage: { prompt_tokens: 100, completion_tokens: 20 } }));
});
before(() => new Promise<void>((r) => server.listen(0, r)));
after(() => { delete process.env.LLM_GATEWAY_URL; server.close(); });

test('a good answer is used, and its tokens are counted', async () => {
  process.env.LLM_GATEWAY_URL = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  answer = 'Hi Theo, we sent $62.00 back to you.';
  assert.deepEqual({ ...(await writer(input)), note: '' }, { text: answer, by: 'model', note: '', tokensIn: 100, tokensOut: 20 });
});

test('an answer with a number of its own is dropped, and still paid for', async () => {
  answer = 'Hi Theo, $62.00 arrives in 3 days.';
  const w = await writer(input);
  assert.equal(w.text, input.fallback);
  assert.match(w.note, /not in its input: 3/);
  assert.equal(w.tokensIn, 100);
});

test('no model, a broken model and a dead address give the fallback', async () => {
  answer = 'broken';
  assert.equal((await writer(input)).by, 'rules');
  process.env.LLM_GATEWAY_URL = 'http://127.0.0.1:1';
  assert.match((await writer(input)).note, /did not answer/);
  delete process.env.LLM_GATEWAY_URL;
  assert.match((await writer(input)).note, /No model is connected/);
});

test('what an answer may not do', () => {
  assert.match(problem('', input), /empty/);
  assert.match(problem('Hi Theo', input), /left out/);
  assert.match(problem('$62.00 ' + 'a'.repeat(600), input), /longer/);
  assert.equal(problem('Hi Theo, $62.00 is coming.', input), '');
});

/* Unit tests for llm/client.js with a mocked OpenAI-style SDK. No key, no network.
   Run: npm test */
'use strict';
const test = require('node:test');
const assert = require('node:assert');
const { config, requireConfig, createLlm, toLlmError, LlmError } = require('../llm/client.js');

const SECRET = 'sk-test-not-a-real-key';
const CFG = config({ LLM_BASE_URL: 'https://gateway.example.invalid', LLM_API_KEY: SECRET, CHAT_MODEL: 'chat-x', EMBED_MODEL: 'embed-x' });
const err = (status, message, name) => Object.assign(new Error(message), { status, ...(name ? { name } : {}) });

function sdk(o = {}) {
  const calls = [];
  return { calls,
    models: { list: () => (async function* () { for (const id of o.models || ['b-model', 'a-model']) yield { id }; })() },
    chat: { completions: { create: async req => { calls.push(req); if (o.chat) return o.chat(req, calls.length); return { choices: [{ message: { content: 'OK' } }] }; } } },
    embeddings: { create: async req => { calls.push(req); if (o.embed) return o.embed(req); return { data: req.input.map((_, i) => ({ index: i, embedding: [i, 1] })).reverse() }; } } };
}

test('config: required variables fail fast with a clear message', () => {
  assert.throws(() => requireConfig(config({}), 'app'), e => e instanceof LlmError && e.code === 'config' && /LLM_BASE_URL, LLM_API_KEY, CHAT_MODEL, EMBED_MODEL/.test(e.message));
  assert.doesNotThrow(() => requireConfig(config({ LLM_BASE_URL: 'u', LLM_API_KEY: 'k' }), 'models'), 'model listing needs only URL + key');
  assert.doesNotThrow(() => requireConfig(config({ LLM_BASE_URL: 'u', LLM_API_KEY: 'k', CHAT_MODEL: 'c', EMBED_MODEL: 'none' }), 'app'));
  assert.strictEqual(config({ EMBED_MODEL: 'none' }).embedModel, '');
  assert.throws(() => requireConfig(config({ LLM_BASE_URL: 'u', LLM_API_KEY: 'k', LLM_CA_CERT: 'Z:/missing/ca.pem' }), 'models'), /LLM_CA_CERT/);
});

test('config: retries capped at 3', () => {
  assert.strictEqual(config({ LLM_MAX_RETRIES: '10' }).maxRetries, 3);
  assert.strictEqual(config({ LLM_MAX_RETRIES: '1' }).maxRetries, 1);
});

test('listModels returns sorted ids', async () => {
  assert.deepStrictEqual(await createLlm(CFG, sdk()).listModels(), ['a-model', 'b-model']);
});

test('chat sends model, temperature and JSON mode; returns text', async () => {
  const m = sdk();
  assert.strictEqual(await createLlm(CFG, m).chat([{ role: 'user', content: 'hi' }], { json: true }), 'OK');
  assert.deepStrictEqual(m.calls[0], { model: 'chat-x', messages: [{ role: 'user', content: 'hi' }], temperature: 0, response_format: { type: 'json_object' } });
});

test('chat retries once without response_format on a non-model 400', async () => {
  const m = sdk({ chat: req => { if (req.response_format) throw err(400, 'response_format not supported'); return { choices: [{ message: { content: '{}' } }] }; } });
  assert.strictEqual(await createLlm(CFG, m).chat([], { json: true }), '{}');
  assert.strictEqual(m.calls.length, 2);
});

test('embed batches and restores input order', async () => {
  const m = sdk();
  const v = await createLlm(CFG, m).embed(Array.from({ length: 70 }, (_, i) => 't' + i));
  assert.strictEqual(v.length, 70); assert.deepStrictEqual(v[0], [0, 1]); assert.deepStrictEqual(v[69], [5, 1]);
  assert.deepStrictEqual(m.calls.map(c => c.input.length), [64, 6]);
});

test('clear error types', async () => {
  const cases = [
    [err(401, 'Unauthorized'), 'auth'], [err(403, 'Forbidden'), 'auth'], [err(429, 'Too many'), 'rate_limit'],
    [err(undefined, 'Request timed out.', 'APIConnectionTimeoutError'), 'timeout'],
    [Object.assign(err(undefined, 'Connection error.', 'APIConnectionError'), { cause: { code: 'ECONNREFUSED' } }), 'connection'],
    [err(404, 'The model `nope` does not exist'), 'unknown_model'], [err(400, 'Invalid model name passed in model=nope'), 'unknown_model'],
    [err(500, 'boom'), 'api']
  ];
  for (const [e, code] of cases) {
    const llm = createLlm(CFG, sdk({ chat: () => { throw e; } }));
    await assert.rejects(llm.chat([]), x => x instanceof LlmError && x.code === code, code);
  }
  const tls = toLlmError(Object.assign(err(undefined, 'Connection error.', 'APIConnectionError'), { cause: { code: 'UNABLE_TO_GET_ISSUER_CERT_LOCALLY' } }));
  assert.match(tls.message, /LLM_CA_CERT/);
});

test('the API key never appears in errors', async () => {
  const llm = createLlm(CFG, sdk({ chat: () => { throw err(401, 'Unauthorized'); }, embed: () => { throw err(500, 'boom'); } }));
  for (const p of [llm.chat([]), llm.embed(['x'])]) await p.then(() => assert.fail(), e => assert.ok(!JSON.stringify({ m: e.message, s: e.stack }).includes(SECRET)));
});

test('embed without a configured model is a config error', async () => {
  await assert.rejects(createLlm({ ...CFG, embedModel: '' }, sdk()).embed(['x']), e => e.code === 'config');
});

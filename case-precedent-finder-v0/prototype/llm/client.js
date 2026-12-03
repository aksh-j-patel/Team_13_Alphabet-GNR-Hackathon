/* The one place that talks to the LLM gateway (LiteLLM, OpenAI-compatible). Server-side only.
     createLlm(cfg) -> { listModels(), chat(messages, opts), embed(texts) }
   Config comes from environment variables (see ../.env.example). The API key is sent as a Bearer token by
   the OpenAI SDK and is never printed, logged or returned. TLS verification always stays on. */
'use strict';
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');

const MAX_RETRIES_CAP = 3;

function loadEnv() {
  // Node 20.12+/22: built-in .env loader; existing environment variables win over the file
  try { process.loadEnvFile(path.join(__dirname, '..', '.env')); } catch {}
}

function config(env) {
  env = env || process.env;
  const num = (v, d) => { const n = parseInt(v, 10); return Number.isFinite(n) && n >= 0 ? n : d; };
  const embed = (env.EMBED_MODEL || '').trim();
  return {
    useLlm: /^(1|true|yes|on)$/i.test(env.USE_LLM || ''),
    baseURL: (env.LLM_BASE_URL || '').trim(),
    apiKey: (env.LLM_API_KEY || '').trim(),
    chatModel: (env.CHAT_MODEL || '').trim(),
    embedModel: /^none$/i.test(embed) ? '' : embed,      // EMBED_MODEL=none -> BM25 retrieval
    embedSet: !!embed,
    caCert: (env.LLM_CA_CERT || '').trim(),
    timeoutMs: num(env.LLM_TIMEOUT_MS, 20000),
    maxRetries: Math.min(MAX_RETRIES_CAP, num(env.LLM_MAX_RETRIES, 3))
  };
}

// Fail fast with a clear message. scope 'models' needs only URL + key; 'app' also needs both model ids.
function requireConfig(cfg, scope) {
  const missing = [];
  if (!cfg.baseURL) missing.push('LLM_BASE_URL');
  if (!cfg.apiKey) missing.push('LLM_API_KEY');
  if (scope !== 'models') { if (!cfg.chatModel) missing.push('CHAT_MODEL'); if (!cfg.embedSet) missing.push('EMBED_MODEL (a model id, or "none" for BM25)'); }
  if (missing.length) throw new LlmError('config', 'Missing required environment variable(s): ' + missing.join(', ') + '. See prototype/.env.example.');
  if (cfg.caCert && !fs.existsSync(cfg.caCert)) throw new LlmError('config', 'LLM_CA_CERT points to a file that does not exist: ' + cfg.caCert);
  return cfg;
}

/* TLS: verification is never disabled. A shell-wide NODE_TLS_REJECT_UNAUTHORIZED=0 is dropped for this process.
   A corporate CA (LLM_CA_CERT=path\to\ca.pem) must be known to Node at start-up, so the entry script is
   re-launched once with NODE_EXTRA_CA_CERTS set. Call this first in every entry point. */
function prepareTls(cfg, log) {
  if (process.env.NODE_TLS_REJECT_UNAUTHORIZED === '0') {
    delete process.env.NODE_TLS_REJECT_UNAUTHORIZED;
    (log || console.warn)('NODE_TLS_REJECT_UNAUTHORIZED=0 was set; ignoring it so TLS certificates are verified.');
  }
  if (cfg.caCert && process.env.NODE_EXTRA_CA_CERTS !== cfg.caCert) {
    const r = spawnSync(process.execPath, [...process.execArgv, ...process.argv.slice(1)], { stdio: 'inherit', env: { ...process.env, NODE_EXTRA_CA_CERTS: cfg.caCert } });
    process.exit(r.status == null ? 1 : r.status);
  }
}

// ---------- Errors ----------
class LlmError extends Error {
  constructor(code, message, status) { super(message); this.name = 'LlmError'; this.code = code; if (status) this.status = status; }
}
// map SDK/transport errors to clear, key-free messages
function toLlmError(e, model) {
  if (e instanceof LlmError) return e;
  const s = e && e.status, name = (e && e.constructor && e.constructor.name) || (e && e.name) || '';
  const msg = String((e && e.message) || '').slice(0, 200);
  if (s === 401 || s === 403) return new LlmError('auth', `Authentication failed (${s}): check LLM_API_KEY and that it may use this model.`, s);
  if (s === 429) return new LlmError('rate_limit', 'Rate limited by the gateway (429) after retries. Try again later.', s);
  if (/Timeout/i.test(name) || /timed? ?out/i.test(msg)) return new LlmError('timeout', 'The LLM request timed out (LLM_TIMEOUT_MS) after retries.');
  if ((s === 404 || s === 400) && /model/i.test(msg)) return new LlmError('unknown_model', `Unknown or unavailable model${model ? ' "' + model + '"' : ''}. Run "npm run models" and use an exact id.`, s);
  if (s === 404) return new LlmError('not_found', 'Endpoint not found (404): check LLM_BASE_URL.', s);
  if (/Connection/i.test(name) || !s) {
    const cause = e && e.cause && (e.cause.code || (e.cause.cause && e.cause.cause.code));
    const tls = /CERT|SELF_SIGNED|ISSUER/i.test(String(cause || ''));
    return new LlmError('connection', tls ? `TLS certificate not trusted (${cause}). Set LLM_CA_CERT to your corporate CA file, or start Node with --use-system-ca.` : `Could not connect to LLM_BASE_URL${cause ? ' (' + cause + ')' : ''}.`);
  }
  return new LlmError('api', `LLM API error${s ? ' ' + s : ''}: ${msg}`, s);
}

// ---------- Client ----------
function createSdk(cfg) {
  const OpenAI = require('openai');                   // loaded lazily so tests and USE_LLM=false need no install
  const Ctor = OpenAI.default || OpenAI.OpenAI || OpenAI;
  // the SDK retries connection errors, 408/409/429 and 5xx with exponential backoff, at most maxRetries times
  return new Ctor({ apiKey: cfg.apiKey, baseURL: cfg.baseURL, timeout: cfg.timeoutMs, maxRetries: cfg.maxRetries });
}

/* createLlm(cfg, sdk?) — sdk is injectable (tests pass a mock with the OpenAI SDK's shape). */
function createLlm(cfg, sdk) {
  let client = sdk || null;
  const get = () => client || (client = createSdk(cfg));

  async function listModels() {
    try { const ids = []; for await (const m of get().models.list()) ids.push(m.id); return ids.sort(); }
    catch (e) { throw toLlmError(e); }
  }
  // chat(messages, { model, json, temperature }) -> assistant text
  async function chat(messages, opts) {
    opts = opts || {};
    const model = opts.model || cfg.chatModel;
    const req = { model, messages, temperature: opts.temperature ?? 0 };
    if (opts.json) req.response_format = { type: 'json_object' };
    try {
      let res;
      try { res = await get().chat.completions.create(req); }
      catch (e) {
        // some gateway models reject response_format; retry once without it (the prompt still asks for JSON)
        if (!(opts.json && e && e.status === 400 && !/model/i.test(String(e.message || '')))) throw e;
        const { response_format, ...plain } = req; res = await get().chat.completions.create(plain);
      }
      const content = res && res.choices && res.choices[0] && res.choices[0].message && res.choices[0].message.content;
      if (typeof content !== 'string') throw new LlmError('api', 'LLM returned no message content.');
      return content;
    } catch (e) { throw toLlmError(e, model); }
  }
  // embed(texts, { model }) -> number[][] in input order (batched)
  async function embed(texts, opts) {
    const model = (opts && opts.model) || cfg.embedModel;
    if (!model) throw new LlmError('config', 'No embedding model configured (EMBED_MODEL).');
    const out = [], B = 64;
    try {
      for (let i = 0; i < texts.length; i += B) {
        const batch = texts.slice(i, i + B);
        const res = await get().embeddings.create({ model, input: batch });
        const rows = (res && res.data || []).slice().sort((a, b) => (a.index ?? 0) - (b.index ?? 0));
        if (rows.length !== batch.length) throw new LlmError('api', 'Embedding count mismatch from gateway.');
        for (const r of rows) out.push(r.embedding);
      }
      return out;
    } catch (e) { throw toLlmError(e, model); }
  }
  return { listModels, chat, embed };
}

module.exports = { loadEnv, config, requireConfig, prepareTls, createLlm, LlmError, toLlmError, MAX_RETRIES_CAP };

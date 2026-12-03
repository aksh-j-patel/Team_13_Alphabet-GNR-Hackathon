/* Local server for the prototype: serves the same static page as `python -m http.server`, plus
     GET  /api/config      -> { useLlm }
     POST /api/precedents  -> LLM precedent finder (only when USE_LLM=true; 404 otherwise)
   The LLM key stays on this server. Run: node server.js  (PORT defaults to 8000) */
'use strict';
const http = require('http');
const fs = require('fs');
const path = require('path');
const E = require('./engine.js');
const { loadEnv, config, requireConfig, prepareTls, createLlm } = require('./llm/client.js');
const { createPrecedentFinder } = require('./llm/precedents.js');

const ROOT = __dirname;
const FILES = ['resolved_cases', 'open_cases', 'bugs', 'playbooks', 'test_tickets', 'product_reference'];
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json; charset=utf-8' };
// only what the page needs is served; .env, .cache, llm/ and node_modules are never exposed
const PUBLIC = p => p === '/index.html' || p === '/engine.js' || /^\/data\/[a-z_]+\.json$/.test(p);

function loadDataset() {
  const raw = {};
  for (const f of FILES) raw[f] = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', f + '.json'), 'utf8'));
  try { const o = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'seed_overlay.json'), 'utf8')); if (o.open_cases) raw.open_cases = raw.open_cases.concat(o.open_cases); } catch {}
  return raw;
}

function send(res, code, body, type) {
  res.writeHead(code, { 'Content-Type': type || 'application/json; charset=utf-8', 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' });
  res.end(typeof body === 'string' || Buffer.isBuffer(body) ? body : JSON.stringify(body));
}
function readJson(req, limit) {
  return new Promise((resolve, reject) => {
    let size = 0; const chunks = [];
    req.on('data', c => { size += c.length; if (size > limit) { reject(Object.assign(new Error('body too large'), { code: 413 })); req.destroy(); } else chunks.push(c); });
    req.on('end', () => { try { resolve(JSON.parse(Buffer.concat(chunks).toString('utf8') || '{}')); } catch { reject(Object.assign(new Error('invalid JSON'), { code: 400 })); } });
    req.on('error', reject);
  });
}

/* createApp({ cfg, llm, raw, log }) -> http.Server (not listening). Tests inject a mock llm. */
function createApp(opts) {
  const cfg = opts.cfg;
  const log = opts.log || (m => console.log('[llm] ' + m));
  let finder = null;
  if (cfg.useLlm) {
    const ix = E.buildIndex(opts.raw || loadDataset());
    finder = createPrecedentFinder({ llm: opts.llm || createLlm(cfg), cfg, ix, cacheFile: opts.cacheFile, log });
  }
  const server = http.createServer(async (req, res) => {
    const url = new URL(req.url, 'http://localhost');
    const p = decodeURIComponent(url.pathname);
    try {
      if (p === '/api/config' && req.method === 'GET') return send(res, 200, { useLlm: !!finder });
      if (p === '/api/precedents') {
        if (!finder) return send(res, 404, { error: 'LLM path disabled (set USE_LLM=true)' });
        if (req.method !== 'POST') return send(res, 405, { error: 'POST only' });
        const body = await readJson(req, 64 * 1024);
        if (typeof body.ticket !== 'string' || !body.ticket.trim()) return send(res, 400, { error: 'ticket (string) is required' });
        return send(res, 200, await finder.find({ ticket: body.ticket, version: body.version, component: body.component }));
      }
      if (req.method !== 'GET' && req.method !== 'HEAD') return send(res, 405, { error: 'method not allowed' });
      const file = p === '/' ? '/index.html' : p;
      if (!PUBLIC(file)) return send(res, 404, 'Not found', 'text/plain; charset=utf-8');
      fs.readFile(path.join(ROOT, file), (err, buf) => err ? send(res, 404, 'Not found', 'text/plain; charset=utf-8') : send(res, 200, buf, TYPES[path.extname(file)]));
    } catch (e) {
      if (e && e.code === 413) return send(res, 413, { error: 'request too large' });
      if (e && e.code === 400) return send(res, 400, { error: 'invalid JSON' });
      log('request failed: ' + (e && e.message));
      send(res, 500, { error: 'internal error' });
    }
  });
  server.finder = finder;
  return server;
}

if (require.main === module) {
  loadEnv();
  const cfg = config();
  if (cfg.useLlm) {
    prepareTls(cfg);
    try { requireConfig(cfg, 'app'); } catch (e) { console.error(e.message); process.exit(1); }
  }
  const port = parseInt(process.env.PORT, 10) || 8000;
  const app = createApp({ cfg });
  app.listen(port, () => {
    console.log(`Serving the prototype at http://localhost:${port}  (LLM path: ${cfg.useLlm ? 'on' : 'off'})`);
    if (app.finder) app.finder.warm();   // embed (or load cached) case vectors in the background
  });
}

module.exports = { createApp, loadDataset };

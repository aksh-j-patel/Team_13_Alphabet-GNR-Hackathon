/* Lists the models the gateway exposes, so CHAT_MODEL / EMBED_MODEL are set from real ids, not guesses.
   Usage: npm run models   (needs only LLM_BASE_URL and LLM_API_KEY, from env or prototype/.env) */
'use strict';
const { loadEnv, config, requireConfig, prepareTls, createLlm } = require('../llm/client.js');

(async () => {
  loadEnv();
  const cfg = config();
  prepareTls(cfg);
  try {
    requireConfig(cfg, 'models');
    const ids = await createLlm(cfg).listModels();
    console.log(`${ids.length} models available at ${cfg.baseURL}:`);
    for (const id of ids) console.log('  ' + id + (/embed/i.test(id) ? '   (looks like an embedding model)' : ''));
  } catch (e) {
    console.error('Could not list models: ' + e.message);
    process.exitCode = 1;
  }
})();

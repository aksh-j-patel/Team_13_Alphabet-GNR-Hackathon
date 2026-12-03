/* End-to-end check of the gateway: lists models, then sends one short request to CHAT_MODEL and EMBED_MODEL.
   Usage: npm run verify   (models must be real ids from `npm run models`; nothing is guessed) */
'use strict';
const { loadEnv, config, requireConfig, prepareTls, createLlm } = require('../llm/client.js');

(async () => {
  loadEnv();
  const cfg = config();
  prepareTls(cfg);
  let ok = true;
  const step = async (label, fn) => { try { console.log(`OK    ${label}: ${await fn()}`); } catch (e) { ok = false; console.log(`FAIL  ${label}: ${e.message}`); } };
  try { requireConfig(cfg, 'models'); } catch (e) { console.error(e.message); process.exit(1); }
  const llm = createLlm(cfg);

  let ids = [];
  await step('list models', async () => { ids = await llm.listModels(); return `${ids.length} available`; });
  const known = m => !ids.length || ids.includes(m) ? '' : ` (warning: "${m}" is not in the model list)`;

  if (!cfg.chatModel) { ok = false; console.log('SKIP  chat: CHAT_MODEL not set. Pick one from: npm run models'); }
  else await step(`chat (${cfg.chatModel})`, async () => JSON.stringify((await llm.chat([{ role: 'user', content: 'Reply with the single word OK.' }], { temperature: 0 })).trim().slice(0, 60)) + known(cfg.chatModel));

  if (!cfg.embedModel) console.log(`SKIP  embed: EMBED_MODEL ${cfg.embedSet ? 'is "none" (BM25 retrieval)' : 'not set'}`);
  else await step(`embed (${cfg.embedModel})`, async () => `vector of ${(await llm.embed(['test sentence']))[0].length} dimensions` + known(cfg.embedModel));

  process.exitCode = ok ? 0 : 1;
})();

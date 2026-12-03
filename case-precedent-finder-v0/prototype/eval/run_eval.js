#!/usr/bin/env node
/* Evaluation harness. Usage:
     node eval/run_eval.js                 -> aggregate metrics for tuning set, dev and blind held-out sets
     node eval/run_eval.js --detail dev    -> per-ticket failures for the dev split only (blind is never itemised)
     node eval/run_eval.js --save NAME     -> also write eval/results_NAME.json
   Metric definitions (also shown on the page):
     hit@3        expected record appears in the top 3 of its lane
     MRR          mean reciprocal rank of the first expected record in its lane
     precision@3  share of the top-3 cards presented as usable (not risk-flagged, confidence >= 0.3) that are labelled relevant
     guardrail    share of trap-specific behaviour checks that pass */
const fs = require('fs'), path = require('path');
const E = require(path.join(__dirname, '..', 'engine.js'));
const D = path.join(__dirname, '..', '..', 'dataset', 'data');
const args = process.argv.slice(2);
const detail = args.includes('--detail') ? args[args.indexOf('--detail') + 1] : null;
const save = args.includes('--save') ? args[args.indexOf('--save') + 1] : null;

const raw = {};
for (const f of ['resolved_cases', 'open_cases', 'bugs', 'playbooks', 'test_tickets', 'product_reference']) raw[f] = JSON.parse(fs.readFileSync(path.join(D, f + '.json'), 'utf8'));
const overlay = JSON.parse(fs.readFileSync(path.join(__dirname, 'seed_overlay.json'), 'utf8'));
raw.open_cases = raw.open_cases.concat(overlay.open_cases || []);
const held = JSON.parse(fs.readFileSync(path.join(__dirname, 'heldout_tickets.json'), 'utf8'));
const ix = E.buildIndex(raw);

const sc = E.scoreAll(ix, held.tickets);
const all = sc.all, splits = { tuning: all.filter(x => x.split === 'tuning'), dev: all.filter(x => x.split === 'dev'), blind: all.filter(x => x.split === 'blind') };
const result = { run_at: new Date().toISOString(), engine_sha: require('crypto').createHash('sha1').update(fs.readFileSync(path.join(__dirname, '..', 'engine.js'))).digest('hex').slice(0, 10), splits: sc.splits, traps: sc.traps };
console.log(JSON.stringify(result, null, 1));
if (detail === 'dev' || detail === 'tuning') for (const x of splits[detail]) if (!x.pass) console.log('\n' + x.id, [...x.retrieval.filter(y => !y.pass).map(y => `MISS ${y.id} (${y.src} rank ${y.rank || '-'})`), ...x.guard.filter(y => !y.pass).map(y => 'FAIL ' + y.label)].join(' | '));
if (detail === 'blind') console.log('\nBlind tickets are reported in aggregate only.');
if (save) fs.writeFileSync(path.join(__dirname, 'results_' + save + '.json'), JSON.stringify(Object.assign(result, { per_ticket: all.map(x => ({ id: x.id, split: x.split, traps: x.traps, pass: x.pass })) }), null, 1));

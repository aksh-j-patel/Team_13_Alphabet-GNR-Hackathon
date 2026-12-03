# Precedent Finder prototype

Live page: https://claude.ai/artifact/7BwEVtyEknQvs6VjCaxokz (private until shared from its Share menu)

## Files
- `index.html`: TSR console (intake, extracted signals, verdict briefing, four ranked lanes, reply draft, scenario bench, feedback log).
- `engine.js`: the triage engine. Pure JS, runs in the browser and in Node.
- `eval/run_eval.js`: scores the tuning, dev and blind held-out sets (hit@3, MRR, precision@3, guardrail checks, per trap). Results and protocol: `eval/RESULTS.md`.
- `eval/heldout_tickets.json` (36 held-out tickets), `eval/seed_overlay.json` (3 seeded open cases for trap T4).
- `test_bench.js`: older quick check on the dataset's 8 test tickets.
- Data comes from `../dataset/data/*.json` (the shared CirrusFlow dataset). The page fetches `data/<file>.json`.

Run locally: copy `index.html`, `engine.js`, `../dataset/data/*.json` and `eval/seed_overlay.json` + `eval/heldout_tickets.json` into one folder under `data/`, then `python3 -m http.server` and open index.html.

## How it works
1. **Signal extraction**: version (case form wins over text), component, error signatures, recent change, environment, symptom concepts. All editable by the TSR, then re-rank.
2. **Retrieval across 4 sources** (resolved, open, bugs, playbooks), no training:
   - concept ontology that maps customer wording and engineering wording to shared failure concepts ("spins forever" and "thread-pool starvation" both mean stall), IDF-weighted;
   - BM25 lexical score;
   - precedent link graph: a matching, verified case lends score to the bug and playbook it was resolved with.
3. **Validity ranking**: error/component overlap, patch-aware version fit ("4.1.0-4.1.4", "4.0.0+", "4.2.x", "all"), resolution quality.
4. **Guardrails**: version mismatch, harmful-on-this-version (e.g. PB-131 flag removed in 4.2.0), already-contains-fix, unverified / no-response closures, deprecated and draft playbooks, Cannot Reproduce / Won't Fix bugs, end-of-life versions, live peer cases, novel issue (no verified fix that addresses the ticket's own symptom above 40%: no fix offered, diagnostic playbooks instead), human in the loop (reply draft only copyable after the TSR ticks "reviewed"; nothing is sent).
5. **Optional "Refine with Claude"** (needs viewer consent on the page): fills missing signals and adds one-sentence rationales for retrieved records only; unknown ids are discarded. It never supplies fix steps.

## Guesses to confirm
- Retrieval uses a hand-built concept ontology plus BM25 rather than an embedding model, because the artifact page can't call an embedding API. Swapping in Vertex AI / Gemini embeddings is the natural production step.
- Guardrails added for the 15 architecture traps: playbook steps copied verbatim from one cited source, emerging cluster with no bug, second-issue split, upgrade advice when a fix exists upstream, near-duplicate collapse, conflicting newer evidence, embedded-instruction detection.
- Confidence threshold 0.40 for "verified fix" and live-incident alerts; weights are hand-tuned on the 8 test tickets, so the 100% score is on the tuning set, not held-out data.
- Feedback is stored per browser (localStorage) for the demo.

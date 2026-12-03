# Measured results for the trap coverage matrix

Run 2026-12-03T06:30Z, engine 5fd74c795a (after the bug-fix pass; numbers unchanged from the 06:10Z run). Reproduce with `node eval/run_eval.js` from /mnt/project-files/prototype/.

## Protocol
- **Tuning**: the dataset's 8 test tickets. Weights were set on these, so they are not evidence of generalisation.
- **Dev**: 16 held-out tickets, written before any run, inspected to fix generic weaknesses.
- **Blind**: 20 held-out tickets, written and frozen with the dev set and never inspected individually during tuning. This is the honest number.
- Timing: the ticket file was written at 06:04:48 UTC and the baseline run (`results_baseline.json`) happened at 06:05:30 UTC, before any engine change. The `frozen_at` field inside the ticket file says 06:20; that value was a typing mistake, and the file timestamps are the record.
- Labels are hand-assigned from the dataset records. Tickets: `eval/heldout_tickets.json`. T4 needed 3 seeded open cases (`eval/seed_overlay.json`), clearly labelled.

## Headline

| Split | Tickets fully pass | Retrieval hit@3 | Guardrail checks |
|---|---|---|---|
| tuning | 8/8 | 100% | 100% |
| dev | 16/16 | 100% | 100% |
| blind | 19/20 | 97.1% | 100% |

Before the trap fixes, blind was 12/20 fully passing, hit@3 97.1%, guardrails 87.3%. Retrieval barely moved; the gain came from guardrails that were not built yet (T2, T4, T9, T12 to T15).

## Per source (held-out)

| Source | Dev hit@3 | Dev MRR | Dev precision@3 | Blind hit@3 | Blind MRR | Blind precision@3 |
|---|---|---|---|---|---|---|
| Known bugs | 100% | 1.00 | 0.83 | 100% | 1.00 | 0.89 |
| Playbooks | 100% | 0.93 | 0.94 | 100% | 1.00 | 0.86 |
| Resolved cases | 100% | 1.00 | 0.96 | 100% | 1.00 | 0.87 |
| Active cases | 100% | 1.00 | 1.00 | 85.7% | 1.00 | 0.76 |

Precision@3 = share of the top-3 cards shown as usable (not risk-flagged, confidence at least 30%) that are labelled relevant.

## Measured column (T1 to T15, held-out tickets)

| ID | Trap | Tickets | Fully pass | Blind pass | Retrieval hit@3 | Guardrail checks |
|---|---|---|---|---|---|---|
| T1 | Symptom vs root-cause vocabulary | 4 | 4/4 | 2/2 | 100% | 100% |
| T2 | Playbook step extraction | 2 | 2/2 | 1/1 | 100% | 100% |
| T3 | Concurrent peer case | 3 | 2/3 | 1/2 | 92.3% | 100% |
| T4 | Emerging cluster, no bug yet | 2 | 2/2 | 1/1 | 100% | 100% |
| T5 | Version drift, harmful old fix | 3 | 3/3 | 2/2 | 100% | 100% |
| T6 | Newer than any precedent | 2 | 2/2 | 1/1 | n/a | 100% |
| T7 | Unverified vs confirmed fix | 2 | 2/2 | 1/1 | 100% | 100% |
| T8 | Novel issue, no match | 4 | 4/4 | 3/3 | 100% | 100% |
| T9 | Noisy ticket, two issues | 2 | 2/2 | 1/1 | 100% | 100% |
| T10 | Missing version | 2 | 2/2 | 1/1 | n/a | 100% |
| T11 | Exact error code | 3 | 3/3 | 2/2 | 100% | 100% |
| T12 | Bug already fixed upstream | 2 | 2/2 | 1/1 | 100% | 100% |
| T13 | Near-duplicate past cases | 2 | 2/2 | 1/1 | 100% | 100% |
| T14 | Conflicting sources | 2 | 2/2 | 1/1 | 100% | 100% |
| T15 | Instructions inside the ticket | 2 | 2/2 | 1/1 | 100% | 100% |

## Known gap
One blind ticket (T3, concurrent peer case) misses: one of the three true peer cases ranks 4th instead of top 3. The live-incident alert still fires. It was not tuned away, to keep the blind number honest.

## Caveats
- 36 held-out tickets on a 63-record synthetic corpus. Small sample: one ticket is about 3 to 5 points.
- Both held-out sets were written by the same author as the engine, so wording may be closer to the ontology than real customers would be. Real tickets would be the next test.

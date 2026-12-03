# Synthetic support dataset (v1)

All records are fictional; there is no real or client data in here. The product is **CirrusFlow**, a made-up hybrid-cloud data integration platform styled after a Google Cloud product. It has these components: Gateway, Batch Sync, Reports, Storage Connector, Scheduler, Console & SSO, Public API, Pipelines and Agent.

## Files (`data/`, each as JSON and CSV)

| File | Rows | What it holds |
|---|---|---|
| `resolved_cases` | 30 | Closed tickets. Each has the customer's own wording, the TSR's technical notes, the root cause, the resolution, `resolution_type` and `resolution_verified` |
| `open_cases` | 9 | Live queue with status, assigned TSR and linked bug. Timestamps are relative to `--now` |
| `bugs` | 11 | Engineering bugs written only in internal vocabulary. Each has a status, `affected_versions`, `fixed_in`, a workaround and error signatures |
| `playbooks` | 13 | Mitigation, diagnostic and how-to runbooks. Each has a status (approved/draft/deprecated), `applies_to_versions`, steps with commands and expected output, a rollback and escalation rules |
| `test_tickets` | 8 | Incoming tickets for the demo, with the matches we expect back (ground truth for the coverage matrix and retrieval accuracy) |
| `product_reference.json` | – | The version timeline, components, TSR names and `dataset_now` |

`resolution_type` takes one of these values: `confirmed_fix`, `workaround`, `customer_config`, `unverified`, `no_response`.

## Regenerating

Run `python3 generate.py --now 2026-12-03T14:30:00Z` just before the demo. This keeps "opened 2 hours ago" true for the active cases. Historical dates don't change.

## Demo scenarios

1. **Plain language to bug and playbook: `CASE-9102`.** The ticket says "big monthly reports just spin when we download them as a spreadsheet". It should match **BUG-2871** ("Thread-pool starvation in CSV serializer"), whose text shares almost no words with the ticket, and **PB-104**, which has the exact steps. CASE-8612 and CASE-8655 are confirmed fixes. Traps: CASE-8718 was closed on a "clear browser cache" guess, CASE-8690 got no response, and CASE-8540 (encoding) and CASE-8302 (PDF) are distractors that share the word "export".
2. **Active incident: `CASE-9104`** (the ticket from the brief). It should surface three open peer cases on 4.2.x: **CASE-9088** (opened 2h ago, linked), **CASE-9079** (Sev1, waiting on engineering) and **CASE-9093** (45 min ago, unassigned and not yet linked). It should also show **BUG-3312** (Fix in Progress, target 4.2.2) and **PB-109**. Traps: there are two older "stuck at 80%" cases with different root causes and versions (disk full on 4.0.1, MTU on 3.9.2).
3. **Version mismatch: `CASE-9107`.** The ticket reports hourly 401s on 4.2.1. Strong matches exist only on 3.9/4.0 (BUG-2650, fixed in 4.0.2). The old fix in **PB-131** (`legacy_token_mode`) is deprecated, and that flag was removed in 4.2.0, so recommending it would actually break the customer. The expected answer is to flag the mismatch, recommend the diagnostic playbooks **PB-140** and **PB-101**, say that no confirmed fix exists, and escalate.

There are five more edge-case tickets: a novel issue with no match (9110), unverified fixes (9111), symptom-to-root-cause for TLS (9112) and DST (9113), and an end-of-life version (3.8, 9114).

## Guesses to confirm (marked by Claude)

- **Fictional product:** I invented CirrusFlow rather than naming real Google Cloud products, so no one confuses it with real bugs. Renaming it is easy if you'd prefer something else.
- **Reused IDs:** CASE-9104, CASE-9088, BUG-3312 and PB-109 come straight from the brief so the judges recognise them. The other IDs are mine.
- **Versions:** the timeline is invented (3.8 is end-of-life and 4.2 is current GA). Scenario 3 uses 4.2.1 as the "newer version" so it doesn't need a 4.3.
- **Size:** the dataset is small and hand-written so every record is coherent. It can be bulked up with filler cases if retrieval needs more noise.
- **Default `dataset_now`:** 2026-12-03 10:00 UTC.

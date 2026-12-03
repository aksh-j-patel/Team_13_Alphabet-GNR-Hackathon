# Case & Precedent Finder (v0) - Team 13, Alphabet AI Hackathon

An intelligent triage assistant for support reps (TSRs). It reads a customer's problem statement and surfaces ranked, version-aware known bugs, troubleshooting playbooks, past resolved cases and live peer cases, each with a cited reason and guardrail warnings. All data is synthetic, for the fictional product CirrusFlow.

## What each folder holds

| Folder | Contents |
|---|---|
| `prototype/` | The working codebase: `index.html` (TSR console), `engine.js` (triage engine, runs in browser and Node), `test_bench.js`, `README.md` (how the engine works), `data/` (dataset copy the page loads), `eval/` (held-out tickets, seed overlay, `run_eval.js`, `RESULTS.md`, baseline and final result JSON). |
| `dataset/` | Synthetic CirrusFlow dataset: `generate.py` (regenerates everything), `README.md`, and `data/` with resolved cases, open cases, bugs, playbooks, test tickets (JSON + CSV) and `product_reference.json`. |
| `docs/` | The three published documentation pages, saved as local HTML: `architecture-and-coverage.html` (architecture diagram, ranking, stack, 15-trap coverage matrix with measured results), `user-guide.html` (TSR field guide), and `prototype/` (a self-contained copy of the published prototype page with its engine and data). |
| `architecture/` | Source of the architecture and coverage matrix page. |
| `guide/` | Source of the user guide page. |
| `brief/` | The original hackathon problem brief (.docx). |

## How to open the prototype

The page loads its data with `fetch`, so browsers block it when opened straight from disk (`file://`). Serve the folder locally instead:

**Windows:** double-click `start-prototype.bat` (needs Python), then open http://localhost:8000

**Any OS:**
```
cd prototype
python -m http.server 8000
```
Then open http://localhost:8000 in a browser. The page opens with demo case CASE-9104 loaded. The three demo buttons (Plain language, Live incident, Version guardrail) load the acceptance scenarios; the **Scenario bench** tab runs the full evaluation live.

The docs pages (`docs/architecture-and-coverage.html`, `docs/user-guide.html`) open directly by double-clicking. They load fonts from Google Fonts, so they look best online. `docs/prototype/` runs the same way as `prototype/` (serve that folder).

The "Refine with Claude" button only appears on the hosted claude.ai page; locally it stays hidden and everything else works.

## Run the evaluation and tests (Node.js)

```
cd prototype
node eval/run_eval.js     # tuning 8, dev 16, blind 20 held-out tickets
node test_bench.js        # quick check on the dataset's 8 test tickets
```
Latest recorded result (see `prototype/eval/RESULTS.md`): blind 19/20 fully pass, hit@3 97.1%, guardrail checks 100%.

## Regenerate the dataset

```
cd dataset
python generate.py --now 2026-12-04T09:00:00Z
```
Then copy `dataset/data/*.json` into `prototype/data/` so open cases show fresh "opened N h ago" ages.

## Live pages (private until shared)

- Prototype: https://claude.ai/artifact/7BwEVtyEknQvs6VjCaxokz
- Architecture and coverage matrix: https://claude.ai/artifact/TCPaRiweKfm3XBRn28kNcq
- User guide: https://claude.ai/artifact/9aNauwKJk9SDUC3e9b7VEP

## Platform

Planned production stack: Google Cloud, Gemini on Vertex AI (Gemini embeddings replace the prototype's concept ontology + BM25). No API keys are stored in this folder; keep keys in environment variables or Secret Manager, never in files.

Exported 3 Dec 2026.

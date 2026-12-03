# Case Intelligence & Precedent Finder — Prototype UI

Interactive AI-Assisted Support Triage & Grounded Resolution Console built for Technical Support Representatives (TSRs).

## Architecture (4 Modular Layers)

1. **TSR Triage Interface (`frontend/`)**: Scannable intake panel, optional signal refinement overrides, categorized & ranked precedent cards with confidence breakdowns, copy-ready CLI steps, source citation modal, feedback/escalation log, interactive Architecture & Flow view, Coverage Matrix, and Knowledge Explorer.
2. **Triage Orchestration Service (`backend/main.py`)**: FastAPI REST API coordinating signal extraction, parallel multi-source scoring, and feedback audit logging.
3. **Unified Knowledge & Context Layer (`backend/knowledge_base.py`)**: Structured repository index spanning Active Current Cases, Known Engineering Bugs, Official Playbooks, and Past Resolved Cases.
4. **Synthesis & Grounding Engine (`backend/triage_engine.py`)**: Concept-cluster semantic bridging, version-drift guardrails, verification weighting, novel-issue fallback (`PB-001`), and human-in-the-loop draft reply generation.

## Quick Start

From the `prototype-ui` directory:

```powershell
python -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Then open **http://127.0.0.1:8000** in your browser.

## Run Automated Acceptance Tests

```powershell
python prototype-ui\backend\test_triage.py
```

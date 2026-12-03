"""Triage Orchestration Service (FastAPI Backend) for Case Intelligence & Precedent Finder."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from knowledge_base import KNOWLEDGE_REPOSITORIES
from triage_engine import TriageBriefing, run_triage_pipeline

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR.parent / "frontend"

app = FastAPI(
    title="Case Intelligence & Precedent Finder API",
    version="1.0.0",
    description="Triage Orchestration Service across Active Cases, Known Bugs, Playbooks, and Past Cases.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Request / Response Models ---

class TriageRequest(BaseModel):
    ticket_id: str = Field(default="CASE-9104")
    severity: str = Field(default="Severity 2 (High)")
    problem_statement: str = Field(min_length=5)
    override_component: Optional[str] = None
    override_version: Optional[str] = None
    override_resource_state: Optional[str] = None
    override_environment: Optional[str] = None
    api_key: Optional[str] = None
    use_llm: bool = False


class FeedbackEvent(BaseModel):
    ticket_id: str
    record_id: str
    action: Literal[
        "helpful",
        "flag_gap",
        "link_duplicate",
        "escalate_engineering",
        "not_relevant",
        "approved_reply",
        "added_knowledge",
    ]
    notes: Optional[str] = None
    tsr_name: str = Field(default="Alex Rivera (TSR)")


class FeedbackRecord(FeedbackEvent):
    id: str
    timestamp_utc: str


class NewKnowledgeRecord(BaseModel):
    repo: Literal["active_cases", "known_bugs", "playbooks", "past_cases"]
    id: str = Field(min_length=2)
    title: str = Field(min_length=3)
    component: str = Field(default="Gateway")
    version: str = Field(default="v4.2")
    status: str = Field(default="Open - Investigating")
    summary: str = Field(min_length=5)
    steps: List[str] = Field(default_factory=list)


# In-memory audit log for hackathon session
FEEDBACK_LOG: List[FeedbackRecord] = []


PRESET_SCENARIOS: List[Dict[str, Any]] = [
    {
        "key": "scenario_1",
        "group": "Core Acceptance Scenarios",
        "badge": "Acceptance 1 & 2",
        "name": "01 · Gateway v4.2 80% Batch Stall (Active Peer + Bug + Playbook)",
        "ticket_id": "CASE-9104",
        "severity": "Severity 2 (High)",
        "problem_statement": (
            "Since upgrading our gateway nodes to v4.2 last night, nightly batch syncs "
            "stall at 80% with a timeout warning, even though CPU and memory look normal."
        ),
        "expected_focus": "Bridges 80% stall -> BUG-3312 pool exhaustion, surfaces live peer CASE-9088 & PB-109.",
    },
    {
        "key": "scenario_2",
        "group": "Core Acceptance Scenarios",
        "badge": "Acceptance 3a (Version Drift)",
        "name": "02 · Gateway v4.2 Slow Exports vs. Legacy v4.0 JVM G1GC Fix",
        "ticket_id": "CASE-9109",
        "severity": "Severity 3 (Medium)",
        "problem_statement": (
            "Our gateway nodes on v4.2 are experiencing slow batch exports. A colleague "
            "mentioned an old JVM G1GC flag fix from v4.0—should we apply that?"
        ),
        "expected_focus": "Flags v4.0 PB-084/CASE-7412/BUG-2811 as obsolete on v4.2 Go runtime.",
    },
    {
        "key": "scenario_3",
        "group": "Core Acceptance Scenarios",
        "badge": "Acceptance 3b (Novel Guardrail)",
        "name": "03 · Gateway v4.3-beta FIPS-140 Hybrid KEM TLS Drop (Novel)",
        "ticket_id": "CASE-9115",
        "severity": "Severity 2 (High)",
        "problem_statement": (
            "After enabling FIPS-140 kernel mode on Ubuntu 24.04 with Gateway v4.3-beta, "
            "webhook TLS handshakes drop with 'ERR_KEM_HYBRID_UNSUPPORTED'."
        ),
        "expected_focus": "Triggers novel guardrail, refuses hallucinated fix, surfaces PB-001.",
    },
    {
        "key": "scenario_4",
        "group": "Symptom-to-Root-Cause Vocabulary Gap",
        "badge": "Vocabulary Gap",
        "name": "04 · Reporting-Engine v4.1 Plain-Language Export Hang",
        "ticket_id": "CASE-9118",
        "severity": "Severity 3 (Medium)",
        "problem_statement": (
            "Reports hang on export after yesterday's update on Reporting-Engine v4.1 "
            "whenever finance runs the large monthly CSV."
        ),
        "expected_focus": "Maps 'reports hang on export' -> CASE-9102, CASE-8615 & PB-092.",
    },
    {
        "key": "scenario_5",
        "group": "Symptom-to-Root-Cause Vocabulary Gap",
        "badge": "Vocabulary Gap",
        "name": "05 · Cache-Layer v3.8 Dashboards Spin Forever After DB Failover",
        "ticket_id": "CASE-9125",
        "severity": "Severity 2 (High)",
        "problem_statement": (
            "Customer dashboards spin forever and never load charts since this morning's "
            "database failover on Cache-Layer v3.8."
        ),
        "expected_focus": "Maps spinning dashboards -> BUG-3180 stale replica pointer & PB-140.",
    },
    {
        "key": "scenario_6",
        "group": "Symptom-to-Root-Cause Vocabulary Gap",
        "badge": "Vocabulary Gap",
        "name": "06 · Queue-Broker v2.9 Invoices Vanish After 200 OK in Peak Hours",
        "ticket_id": "CASE-9128",
        "severity": "Severity 1 (Critical)",
        "problem_statement": (
            "Customers upload PDF invoices and get 200 OK, but the files silently vanish "
            "before reaching billing during peak traffic on Queue-Broker v2.9."
        ),
        "expected_focus": "Maps silent vanish -> BUG-3095 ring-buffer overflow & PB-144 WAL sync.",
    },
    {
        "key": "scenario_7",
        "group": "Symptom-to-Root-Cause Vocabulary Gap",
        "badge": "Vocabulary Gap",
        "name": "07 · Auth-Service v4.1 Mobile App Logs Users Out Every 15 Minutes",
        "ticket_id": "CASE-9131",
        "severity": "Severity 3 (Medium)",
        "problem_statement": (
            "Mobile field technicians keep getting kicked back to the login screen every "
            "15 minutes even with Remember Me enabled on Auth-Service v4.1."
        ),
        "expected_focus": "Maps 15-min mobile logout -> BUG-3210 sliding TTL & PB-148.",
    },
    {
        "key": "scenario_8",
        "group": "Symptom-to-Root-Cause Vocabulary Gap",
        "badge": "Vocabulary Gap",
        "name": "08 · Webhook-Dispatcher v3.4 Fraud Alerts Arrive 40 Minutes Late",
        "ticket_id": "CASE-9134",
        "severity": "Severity 2 (High)",
        "problem_statement": (
            "Real-time fraud alert webhooks are arriving 35 to 45 minutes late after we "
            "added 12 new partner endpoints on Webhook-Dispatcher v3.4."
        ),
        "expected_focus": "Maps late webhooks -> BUG-3260 head-of-line FIFO blocking & PB-152.",
    },
    {
        "key": "scenario_9",
        "group": "Active Concurrent Peer Incidents",
        "badge": "Live Peer Alert",
        "name": "09 · Auth-Service v4.2 Intermittent SSO HTTP 401 Failures",
        "ticket_id": "CASE-9122",
        "severity": "Severity 1 (Critical)",
        "problem_statement": (
            "Enterprise users on Auth-Service v4.2 are getting intermittent HTTP 401 errors "
            "during SSO logins and OAuth token refresh."
        ),
        "expected_focus": "Links live peer CASE-9101, BUG-3340 (JWKS race), and PB-115.",
    },
    {
        "key": "scenario_10",
        "group": "Active Concurrent Peer Incidents",
        "badge": "Live Peer Alert",
        "name": "10 · Gateway v4.2 EU-West Pods EAI_AGAIN DNS Errors on Autoscale",
        "ticket_id": "CASE-9137",
        "severity": "Severity 1 (Critical)",
        "problem_statement": (
            "New Gateway v4.2 pods in eu-west fail upstream API calls with EAI_AGAIN DNS "
            "errors right after horizontal autoscaling."
        ),
        "expected_focus": "Links live peer CASE-9103, BUG-3355 (CoreDNS UDP), and PB-121.",
    },
    {
        "key": "scenario_11",
        "group": "Active Concurrent Peer Incidents",
        "badge": "Live Peer Alert",
        "name": "11 · Search-Indexer v5.1 Stale Results After Bulk Product Import",
        "ticket_id": "CASE-9140",
        "severity": "Severity 2 (High)",
        "problem_statement": (
            "Product catalog updates via Bulk API succeed on Search-Indexer v5.1, but "
            "newly added SKUs do not appear in customer search for hours."
        ),
        "expected_focus": "Links live peer CASE-9105, BUG-3408, and PB-130.",
    },
    {
        "key": "scenario_12",
        "group": "Active Concurrent Peer Incidents",
        "badge": "Live Peer Alert",
        "name": "12 · Reporting-Engine v4.1 Scheduled PDF Exports Timing Out",
        "ticket_id": "CASE-9143",
        "severity": "Severity 3 (Medium)",
        "problem_statement": (
            "Automated end-of-day PDF compliance reports time out at the 5-minute mark on "
            "Reporting-Engine v4.1 when row counts exceed 500k."
        ),
        "expected_focus": "Links live peer CASE-9102 and streaming playbook PB-092.",
    },
    {
        "key": "scenario_13",
        "group": "Version Drift & Unverified Traps",
        "badge": "Version Drift Trap",
        "name": "13 · Auth-Service v4.2 SAML Error vs. Deprecated v3.9 SHA-1 Flag",
        "ticket_id": "CASE-9146",
        "severity": "Severity 2 (High)",
        "problem_statement": (
            "SSO SAML assertions fail on Auth-Service v4.2; an old wiki suggests setting "
            "saml.allow_sha1_fallback=true from v3.9—is that safe?"
        ),
        "expected_focus": "Flags PB-061 (v3.9) as Version Mismatch / Outdated & insecure.",
    },
    {
        "key": "scenario_14",
        "group": "Version Drift & Unverified Traps",
        "badge": "Version Drift Trap",
        "name": "14 · Reporting-Engine v4.2 Memory Climb vs. Legacy v4.0 Buffer Fix",
        "ticket_id": "CASE-9149",
        "severity": "Severity 3 (Medium)",
        "problem_statement": (
            "Reporting-Engine v4.2 worker memory climbs during huge CSV exports; should we "
            "apply the old v4.0 BUG-2904 patch?"
        ),
        "expected_focus": "Flags v4.0 BUG-2904 as outdated and recommends v4.2 PB-092 streaming.",
    },
    {
        "key": "scenario_15",
        "group": "Version Drift & Unverified Traps",
        "badge": "Unverified Fix Trap",
        "name": "15 · Gateway v4.2 Sync Slowness vs. Unverified TLS Bypass Note",
        "ticket_id": "CASE-9152",
        "severity": "Severity 3 (Medium)",
        "problem_statement": (
            "Gateway v4.2 syncs are sluggish during maintenance windows; someone found an "
            "old ticket suggesting disabling TLS inspection."
        ),
        "expected_focus": "Down-ranks CASE-8102 with UNVERIFIED RESOLUTION warning.",
    },
    {
        "key": "scenario_16",
        "group": "Version Drift & Unverified Traps",
        "badge": "Version Drift Trap",
        "name": "16 · Cache-Layer v3.8 Early Eviction vs. Outdated v3.2 Policy",
        "ticket_id": "CASE-9155",
        "severity": "Severity 3 (Medium)",
        "problem_statement": (
            "Cache-Layer v3.8 is evicting session keys early; an engineer suggested copying "
            "v3.2 maxmemory-policy volatile-ttl from CASE-6105."
        ),
        "expected_focus": "Flags v3.2 CASE-6105 as Version Mismatch / Outdated on v3.8.",
    },
    {
        "key": "scenario_17",
        "group": "Novel & Low-Confidence Guardrails",
        "badge": "Novel Edge Case",
        "name": "17 · Gateway v4.3-rc1 Graviton4 ARM64 cgroup v2 OOM Kill",
        "ticket_id": "CASE-9158",
        "severity": "Severity 2 (High)",
        "problem_statement": (
            "After migrating Gateway v4.3-rc1 to AWS Graviton4 ARM64 nodes with cgroup v2, "
            "workers die with 'ERR_CGROUP_MEM_PRESSURE_SIG9'."
        ),
        "expected_focus": "Triggers Novel Guardrail -> PB-001 diagnostic capture + escalation.",
    },
    {
        "key": "scenario_18",
        "group": "Novel & Low-Confidence Guardrails",
        "badge": "Novel Edge Case",
        "name": "18 · Auth-Service v4.3-alpha IPv6-Only mTLS Scope ID Drop",
        "ticket_id": "CASE-9161",
        "severity": "Severity 2 (High)",
        "problem_statement": (
            "In our new IPv6-only Kubernetes cluster running Auth-Service v4.3-alpha, mTLS "
            "peer discovery fails with 'ERR_V6_SCOPE_ID_MISSING'."
        ),
        "expected_focus": "Triggers Novel Guardrail -> PB-001 without hallucinating v4.2 fixes.",
    },
    {
        "key": "scenario_19",
        "group": "Novel & Low-Confidence Guardrails",
        "badge": "Novel Edge Case",
        "name": "19 · Queue-Broker v3.5-preview Luna HSM PKCS11 Slot Lock Panic",
        "ticket_id": "CASE-9164",
        "severity": "Severity 1 (Critical)",
        "problem_statement": (
            "Queue-Broker v3.5-preview panics on startup with 'PKCS11_SLOT_LOCK_TIMEOUT' "
            "when using Luna HSM firmware 7.9."
        ),
        "expected_focus": "Triggers Novel Guardrail -> PB-001 + Engineering escalation.",
    },
    {
        "key": "scenario_20",
        "group": "Novel & Low-Confidence Guardrails",
        "badge": "Novel Edge Case",
        "name": "20 · Audit-Vault v5.2-canary Merkle Epoch Skew After Leap-Second",
        "ticket_id": "CASE-9167",
        "severity": "Severity 2 (High)",
        "problem_statement": (
            "Audit-Vault v5.2-canary reports 'ERR_MERKLE_EPOCH_SKEW' during cross-region "
            "ledger verification after leap-second NTP adjustment."
        ),
        "expected_focus": "Triggers Novel Guardrail -> PB-001 without inventing root cause.",
    },
]


COVERAGE_MATRIX: List[Dict[str, str]] = [
    {
        "scenario_id": "COV-01",
        "category": "Symptom-to-Root-Cause Mapping",
        "preset_key": "scenario_1",
        "input_summary": "Non-technical 'stalls at 80% with normal CPU/memory' on Gateway v4.2",
        "expected_behavior": "Bridge vocabulary gap to BUG-3312 (async worker pool exhaustion), PB-109, and CASE-8840",
        "guardrail_verified": "Strict citation of CLI commands & config keys",
        "status": "Verified",
    },
    {
        "scenario_id": "COV-02",
        "category": "Active Incident & Concurrent Case Detection",
        "preset_key": "scenario_1",
        "input_summary": "New Gateway v4.2 ticket while CASE-9088 is open (2h ago)",
        "expected_behavior": "Surface live peer alert CASE-9088 with assigned TSR (@pnair) & linked bug BUG-3312",
        "guardrail_verified": "Prevents duplicate parallel investigation across TSRs",
        "status": "Verified",
    },
    {
        "scenario_id": "COV-03",
        "category": "Version & Environment Drift Guardrail",
        "preset_key": "scenario_2",
        "input_summary": "Customer on v4.2 asks whether to apply legacy v4.0 JVM G1GC flag",
        "expected_behavior": "Mark PB-084 / CASE-7412 / BUG-2811 as 'Version Mismatch / Outdated' with explicit warning",
        "guardrail_verified": "Blocks obsolete JVM options on Go-based v4.2+ nodes",
        "status": "Verified",
    },
    {
        "scenario_id": "COV-04",
        "category": "Unverified vs. Confirmed Fix Weighting",
        "preset_key": "scenario_1",
        "input_summary": "Past ticket CASE-8102 closed with 'No Customer Response' & speculative TLS guess",
        "expected_behavior": "Down-rank CASE-8102 below verified records and attach UNVERIFIED warning badge",
        "guardrail_verified": "Prevents speculative TSR notes from masquerading as official fixes",
        "status": "Verified",
    },
    {
        "scenario_id": "COV-05",
        "category": "Novel Issue Fallback Guardrail",
        "preset_key": "scenario_3",
        "input_summary": "Ubuntu 24.04 + FIPS-140 + Gateway v4.3-beta 'ERR_KEM_HYBRID_UNSUPPORTED'",
        "expected_behavior": "Set low-confidence banner, suppress unrelated v4.2 batch bugs, surface PB-001 + Escalation",
        "guardrail_verified": "Zero hallucinated root causes or fabricated commands",
        "status": "Verified",
    },
    {
        "scenario_id": "COV-06",
        "category": "Cross-Component Vocabulary Bridge",
        "preset_key": "scenario_4",
        "input_summary": "Plain-language 'Reports hang on export after yesterday's update' on v4.1",
        "expected_behavior": "Surface active peer CASE-9102, resolved CASE-8615, and PB-092 streaming workaround",
        "guardrail_verified": "Prioritizes v4.1 streaming fix over legacy v4.0 BUG-2904",
        "status": "Verified",
    },
]


# --- API Endpoints ---

@app.get("/api/health")
def health_check() -> Dict[str, Any]:
    total_records = sum(len(v) for v in KNOWLEDGE_REPOSITORIES.values())
    return {
        "status": "ok",
        "service": "Case Intelligence & Precedent Finder",
        "repositories": {k: len(v) for k, v in KNOWLEDGE_REPOSITORIES.items()},
        "total_records": total_records,
    }


@app.get("/api/presets")
def get_presets() -> List[Dict[str, Any]]:
    return PRESET_SCENARIOS


@app.get("/api/knowledge")
def get_knowledge(category: Optional[str] = None, query: Optional[str] = None) -> Dict[str, Any]:
    repos = KNOWLEDGE_REPOSITORIES
    if category and category in repos:
        filtered = {category: repos[category]}
    else:
        filtered = dict(repos)

    if query:
        q = query.lower().strip()
        result: Dict[str, List[Dict[str, Any]]] = {}
        for k, items in filtered.items():
            matched_items = [
                item for item in items
                if q in str(item).lower()
            ]
            result[k] = matched_items
        return result
    return filtered


@app.post("/api/knowledge")
def add_knowledge_record(item: NewKnowledgeRecord) -> Dict[str, Any]:
    existing_ids = {
        rec.get("id")
        for repo_list in KNOWLEDGE_REPOSITORIES.values()
        for rec in repo_list
    }
    if item.id in existing_ids:
        raise HTTPException(status_code=409, detail=f"Record ID {item.id} already exists.")

    versions = [v.strip() for v in item.version.split(",") if v.strip()] or ["v4.2"]
    record: Dict[str, Any] = {
        "id": item.id.strip(),
        "title": item.title.strip(),
        "component": item.component.strip(),
        "steps": item.steps or [],
        "source_url": f"custom://{item.repo}/{item.id.strip()}",
    }

    if item.repo == "active_cases":
        record.update({
            "status": item.status,
            "opened_ago": "Just now",
            "assigned_tsr": "Alex Rivera (@arivera)",
            "version": versions[0],
            "description": item.summary,
            "symptoms": [item.title],
        })
    elif item.repo == "known_bugs":
        record.update({
            "status": item.status,
            "affected_versions": versions,
            "fixed_in_version": "TBD",
            "root_cause": item.summary,
            "symptoms": [item.title],
        })
    elif item.repo == "playbooks":
        record.update({
            "approval_status": item.status or "Official / Verified",
            "applicable_versions": versions,
            "summary": item.summary,
        })
    else:
        record.update({
            "resolution_status": item.status or "Confirmed Fix",
            "version": versions[0],
            "summary": item.summary,
            "resolution": item.summary,
        })

    KNOWLEDGE_REPOSITORIES[item.repo].insert(0, record)
    return {"status": "created", "repo": item.repo, "record": record}


@app.get("/api/coverage-matrix")
def get_coverage_matrix() -> List[Dict[str, str]]:
    return COVERAGE_MATRIX


@app.post("/api/triage", response_model=TriageBriefing)
def execute_triage(payload: TriageRequest) -> TriageBriefing:
    try:
        return run_triage_pipeline(
            ticket_id=payload.ticket_id,
            severity=payload.severity,
            problem_statement=payload.problem_statement,
            override_component=payload.override_component,
            override_version=payload.override_version,
            override_resource_state=payload.override_resource_state,
            override_environment=payload.override_environment,
            api_key=payload.api_key,
            use_llm=payload.use_llm,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/feedback", response_model=List[FeedbackRecord])
def list_feedback() -> List[FeedbackRecord]:
    return list(reversed(FEEDBACK_LOG))


@app.post("/api/feedback", response_model=FeedbackRecord)
def log_feedback(event: FeedbackEvent) -> FeedbackRecord:
    record = FeedbackRecord(
        id=f"FB-{len(FEEDBACK_LOG) + 1:04d}",
        timestamp_utc=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        **event.model_dump(),
    )
    FEEDBACK_LOG.append(record)
    return record


# --- Static Frontend Mounting ---

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def serve_index() -> FileResponse:
    index_path = FRONTEND_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend index.html not found")
    return FileResponse(str(index_path), headers={"Cache-Control": "no-store"})


@app.get("/{asset_name}")
def serve_root_asset(asset_name: str) -> FileResponse:
    if asset_name in ("styles.css", "app.js", "local_engine.js"):
        asset_path = FRONTEND_DIR / asset_name
        if asset_path.exists():
            return FileResponse(str(asset_path), headers={"Cache-Control": "no-store"})
    raise HTTPException(status_code=404, detail="Not found")

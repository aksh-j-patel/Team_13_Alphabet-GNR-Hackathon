#!/usr/bin/env python3
"""
Synthetic support dataset for the Case Intelligence & Precedent Finder hackathon.

All data is fictional. Product: "CirrusFlow", a made-up hybrid-cloud data
integration platform in the style of a Google Cloud product (gateway nodes,
batch sync, reports, storage connector, scheduler, console/SSO, public API).

Usage:
    python3 generate.py                 # timestamps relative to 2026-12-03T10:00:00Z
    python3 generate.py --now 2026-12-03T14:30:00Z   # re-anchor before the live demo

Open-case timestamps ("opened 2 hours ago") are computed from --now so the
"active incident" scenario always looks live. Historical dates are absolute.
Writes JSON + CSV for each source into ./data next to this script.
"""
import argparse, csv, json, os
from datetime import datetime, timedelta, timezone

PRODUCT = "CirrusFlow"

# ---------------------------------------------------------------------------
# Version timeline (fictional)
# ---------------------------------------------------------------------------
VERSIONS = [
    {"version": "3.8", "released": "2024-03-04", "status": "end_of_life (2025-09-30)"},
    {"version": "3.9", "released": "2025-01-20", "status": "maintenance (latest 3.9.5)"},
    {"version": "4.0", "released": "2025-05-12", "status": "maintenance (latest 4.0.3)"},
    {"version": "4.1", "released": "2025-10-06", "status": "supported (latest 4.1.4)"},
    {"version": "4.2", "released": "2026-11-18", "status": "current GA (4.2.0 on 2026-11-18, 4.2.1 on 2026-11-30)"},
]

COMPONENTS = {
    "Gateway": "On-prem / VM gateway nodes that move data between customer systems and the cloud.",
    "Batch Sync": "Scheduled bulk sync jobs executed by gateway batch workers.",
    "Reports": "Reporting service: dashboards, scheduled reports, CSV/PDF export.",
    "Storage Connector": "Connector that reads/writes cloud object storage buckets using OAuth / workload identity.",
    "Scheduler": "Cron-style job scheduler for syncs and reports.",
    "Console & SSO": "Web console, SAML/OIDC single sign-on, roles.",
    "Public API": "REST API and client SDKs.",
    "Pipelines": "Streaming/transform pipelines with schema mapping.",
    "Agent": "Lightweight host agent (Windows/Linux) used on 3.x deployments.",
}

# ---------------------------------------------------------------------------
# Known bugs (engineering vocabulary on purpose: no customer-facing phrasing)
# ---------------------------------------------------------------------------
BUGS = [
    dict(bug_id="BUG-2871", component="Reports", priority="P1", status="Fixed",
         title="Thread-pool starvation in CSV serializer for exports exceeding ~50k rows",
         affected_versions=["4.1.0", "4.1.1", "4.1.2"], fixed_in="4.1.3",
         description="ExportWorkerPool uses a bounded pool (size 8) shared between row serialization and "
                     "S3-style multipart flush. For result sets above ~50k rows the flush tasks block waiting on "
                     "serializer tasks that are themselves queued behind them, starving the pool. Export job never "
                     "transitions out of RUNNING; HTTP request is held open until the LB idle timeout.",
         error_signatures=["ExportWorkerPool: queue saturated (8/8 active, 0 idle)",
                           "WARN CsvSerializer - flush wait exceeded 30000ms",
                           "504 Gateway Timeout on /api/v2/reports/export"],
         workaround="Set reports.export.max_rows_per_chunk=20000 and restart reporting-svc; or upgrade to 4.1.3.",
         created_at="2025-10-21", updated_at="2025-11-14", linked_playbooks=["PB-104"]),
    dict(bug_id="BUG-3312", component="Batch Sync", priority="P1", status="Fix in Progress",
         title="Connection pool exhaustion in v4.2 async batch worker under high latency",
         affected_versions=["4.2.0", "4.2.1"], fixed_in=None, target_fix="4.2.2 (ETA 2026-12-10, not committed)",
         description="4.2 moved batch workers to the async I/O runtime. Upstream connections are no longer released "
                     "when a commit acknowledgement exceeds 5s RTT; pool (default max 32) drains as the job reaches "
                     "the final commit phase (~75-85% progress). Workers then block on PoolTimeoutException and the job "
                     "is marked STALLED. Host CPU/memory remain nominal because threads are parked, not busy.",
         error_signatures=["PoolTimeoutException: Timeout waiting for idle connection (32/32 leased)",
                           "BatchWorker[async] commit ack RTT > 5000ms",
                           "job_state=STALLED progress=0.8"],
         workaround="See PB-109: raise gateway.batch.pool.max_connections to 128 and set "
                    "gateway.batch.worker.mode=sync until 4.2.2.",
         created_at="2026-12-01", updated_at="2026-12-03", linked_playbooks=["PB-109"]),
    dict(bug_id="BUG-2650", component="Storage Connector", priority="P2", status="Fixed",
         title="OAuth refresh-token race in StorageConnector legacy TokenCache",
         affected_versions=["3.9.0", "3.9.1", "3.9.2", "3.9.3", "4.0.0", "4.0.1"], fixed_in="4.0.2",
         description="Concurrent requests near access-token expiry (60 min) each trigger refresh; the second refresh "
                     "invalidates the first token while it is still in use, producing intermittent 401s for ~1-2 min "
                     "every hour. Fixed by single-flight refresh in TokenCache.",
         error_signatures=["401 UNAUTHENTICATED: Request had invalid authentication credentials",
                           "TokenCache: refresh already in flight, token generation mismatch",
                           "StorageConnector write failed after 3 retries"],
         workaround="Set connector.auth.legacy_token_mode=true (serializes refresh) or upgrade to 4.0.2.",
         notes="4.2.0 replaced TokenCache with the workload-identity credential provider; "
               "connector.auth.legacy_token_mode was REMOVED in 4.2.0 and is rejected at startup if present.",
         created_at="2025-02-11", updated_at="2025-06-03", linked_playbooks=["PB-131"]),
    dict(bug_id="BUG-2410", component="Reports", priority="P3", status="Fixed",
         title="PDF renderer drops pages when embedded font subset exceeds 64KB",
         affected_versions=["3.9.3", "3.9.4"], fixed_in="3.9.5",
         description="pdfgen font subsetting overflows a 16-bit offset for large CJK subsets; affected pages render empty.",
         error_signatures=["pdfgen: subset table offset overflow", "FontSubsetter: truncated glyf table"],
         workaround="Switch report font to the default Noto Sans; upgrade to 3.9.5.",
         created_at="2025-03-02", updated_at="2025-04-10", linked_playbooks=[]),
    dict(bug_id="BUG-2533", component="Scheduler", priority="P2", status="Fixed",
         title="Cron trigger evaluated twice across DST fall-back boundary",
         affected_versions=["3.9.0-3.9.5", "4.0.0", "4.0.1", "4.0.2"], fixed_in="4.0.3",
         description="Scheduler computes next-fire in local wall time; during the repeated hour at DST fall-back the "
                     "trigger matches twice. Jobs with wall-clock schedules between 01:00-02:00 run twice.",
         error_signatures=["Scheduler: duplicate fire suppressed=false job_id=", "next_fire_time regressed"],
         workaround="Set schedule timezone to UTC for affected jobs (PB-112).",
         created_at="2025-11-03", updated_at="2025-12-01", linked_playbooks=["PB-112"]),
    dict(bug_id="BUG-2988", component="Gateway", priority="P2", status="Fixed",
         title="TLS context not reloaded after certificate rotation; stale intermediate chain served",
         affected_versions=["4.1.0", "4.1.1", "4.1.2", "4.1.3"], fixed_in="4.1.4",
         description="Gateway hot-reloads the leaf cert on file change but keeps the cached intermediate chain from "
                     "process start. Clients that validate the full chain fail after the CA rotates intermediates.",
         error_signatures=["SSLHandshakeException: PKIX path building failed",
                           "x509: certificate signed by unknown authority",
                           "TlsReloader: leaf reloaded, chain unchanged"],
         workaround="Restart gateway service after replacing certificates (PB-115).",
         created_at="2026-01-14", updated_at="2026-03-02", linked_playbooks=["PB-115"]),
    dict(bug_id="BUG-3107", component="Storage Connector", priority="P3", status="Triaged",
         title="Multipart upload threshold ignored for objects > 5GB; falls back to single-stream PUT",
         affected_versions=["4.1.0-4.1.4", "4.2.0", "4.2.1"], fixed_in=None,
         description="Config key connector.upload.multipart_threshold_mb is read as int32 bytes, overflowing for values "
                     "above 2047MB, so large objects use single-stream upload with no parallelism.",
         error_signatures=["UploadPlanner: strategy=SINGLE_STREAM size=", "multipart_threshold overflow"],
         workaround="Set connector.upload.multipart_threshold_mb to 1024 or lower (PB-125).",
         created_at="2026-06-18", updated_at="2026-11-20", linked_playbooks=["PB-125"]),
    dict(bug_id="BUG-3240", component="Pipelines", priority="P2", status="New",
         title="SchemaMapper silently drops rows when source adds nullable column mid-stream",
         affected_versions=["4.2.0", "4.2.1"], fixed_in=None,
         description="On schema change event, SchemaMapper rebuilds projection but in-flight batch uses old projection; "
                     "rows failing projection are counted as filtered, not errored. No alert raised.",
         error_signatures=["SchemaMapper: projection rebuilt v=", "rows_filtered spike with filter=none"],
         workaround=None,
         created_at="2026-11-29", updated_at="2026-12-02", linked_playbooks=[]),
    dict(bug_id="BUG-2299", component="Agent", priority="P3", status="Won't Fix",
         title="Handle leak in Windows agent file watcher (ReadDirectoryChangesW) on 3.8",
         affected_versions=["3.8.0-3.8.6"], fixed_in=None,
         description="Agent leaks a handle per watched-directory re-scan. Memory grows ~40MB/day. 3.8 is end-of-life; "
                     "agent replaced by gateway file-watch in 4.x.",
         error_signatures=["CirrusAgent.exe private bytes > 2GB", "Event ID 2004 Resource Exhaustion Detector"],
         workaround="Scheduled agent restart; upgrade to 4.x gateway.",
         created_at="2025-06-09", updated_at="2025-10-01", linked_playbooks=[]),
    dict(bug_id="BUG-3015", component="Reports", priority="P3", status="Cannot Reproduce",
         title="Scheduled report delivery attaches 0-byte file intermittently",
         affected_versions=["4.1.2", "4.1.3"], fixed_in=None,
         description="Reported by 3 customers; engineering could not reproduce. Suspected race between render "
                     "completion and mailer pickup, unconfirmed. Needs render-svc and mailer logs from same window.",
         error_signatures=["Mailer: attachment size=0", "render job finished after mail dispatch"],
         workaround=None,
         created_at="2026-02-20", updated_at="2026-05-11", linked_playbooks=["PB-127"]),
    dict(bug_id="BUG-3198", component="Public API", priority="P4", status="Fixed",
         title="Retry-After header missing on 429 responses from /v2/jobs",
         affected_versions=["4.1.0-4.1.3"], fixed_in="4.1.4",
         description="Rate limiter returned 429 without Retry-After, so SDK retried immediately and amplified bursts.",
         error_signatures=["429 RESOURCE_EXHAUSTED", "Retry-After: <absent>"],
         workaround="Client-side exponential backoff (PB-121).",
         created_at="2026-04-02", updated_at="2026-06-15", linked_playbooks=["PB-121"]),
]

# ---------------------------------------------------------------------------
# Playbooks
# ---------------------------------------------------------------------------
def S(action, command=None, expected=None):
    d = {"action": action}
    if command: d["command"] = command
    if expected: d["expected"] = expected
    return d

PLAYBOOKS = [
    dict(playbook_id="PB-100", type="diagnostic", status="approved", component="Gateway",
         title="Gateway support bundle and baseline diagnostic collection",
         applies_to_versions=["all"], last_reviewed="2026-11-20", linked_bugs=[],
         summary="Version-agnostic first-response data collection for any gateway or sync issue with no known match. "
                 "Collects what engineering needs to open a new bug. Does not change configuration.",
         steps=[S("Record exact version and build of every gateway node.", "cirrusctl version --all-nodes"),
                S("Generate a support bundle covering the incident window.", "cirrusctl support-bundle --since 6h --out /tmp/bundle.tgz"),
                S("Capture node health and cluster membership.", "cirrusctl nodes status --verbose"),
                S("Note recent changes: upgrades, network, certificates, config.", None, "Change list with timestamps"),
                S("Attach bundle to the case and escalate if Sev1/Sev2 or >2 customers affected.")],
         verification="Bundle uploaded, version + change timeline recorded on the case.",
         escalation_criteria="Sev1/Sev2, multiple customers, or data loss suspected."),
    dict(playbook_id="PB-101", type="diagnostic", status="approved", component="All",
         title="Triage checklist for a suspected regression after upgrade",
         applies_to_versions=["all"], last_reviewed="2026-11-25", linked_bugs=[],
         summary="Steps to confirm whether an issue is a new regression introduced by an upgrade and to check for "
                 "concurrent reports before deep troubleshooting.",
         steps=[S("Confirm previous and current version and upgrade time.", "cirrusctl version --history"),
                S("Search open cases on the same version and component opened in the last 72h."),
                S("Check whether the issue reproduces on a node not yet upgraded (if mixed cluster)."),
                S("If 2+ customers match, link cases and request an engineering bug.")],
         verification="Regression confirmed or ruled out; peer cases linked.",
         escalation_criteria="Two or more customers on same version with same symptom."),
    dict(playbook_id="PB-104", type="mitigation", status="approved", component="Reports",
         title="Resolving report export hangs caused by CSV serializer starvation (BUG-2871)",
         applies_to_versions=["4.1.0", "4.1.1", "4.1.2"], last_reviewed="2025-11-20", linked_bugs=["BUG-2871"],
         summary="Large CSV exports hang indefinitely on 4.1.0-4.1.2. Confirm via logs, apply chunking workaround, "
                 "then upgrade to 4.1.3 for the permanent fix.",
         prerequisites=["Admin access to reporting-svc config", "Maintenance window for a service restart (~1 min)"],
         steps=[S("Confirm version is 4.1.0-4.1.2.", "cirrusctl version --component reports", "4.1.0, 4.1.1 or 4.1.2"),
                S("Check reporting logs for pool saturation during a stuck export.",
                  "cirrusctl logs reporting-svc --since 1h | grep 'ExportWorkerPool: queue saturated'",
                  "One or more 'queue saturated (8/8 active, 0 idle)' lines"),
                S("Set export chunk size.", "cirrusctl config set reports.export.max_rows_per_chunk 20000"),
                S("Restart the reporting service.", "cirrusctl restart reporting-svc"),
                S("Retry the export and confirm it completes.", None, "Export completes; file downloads"),
                S("Schedule upgrade to 4.1.3 or later, then remove the chunk override.",
                  "cirrusctl config unset reports.export.max_rows_per_chunk")],
         verification="Export of the original report completes; no 'queue saturated' lines during export.",
         rollback="cirrusctl config unset reports.export.max_rows_per_chunk && cirrusctl restart reporting-svc",
         escalation_criteria="Hang persists after chunking on 4.1.0-4.1.2, or occurs on 4.1.3+ (not this bug)."),
    dict(playbook_id="PB-109", type="mitigation", status="approved", component="Batch Sync",
         title="Mitigating v4.2 batch worker pool exhaustion (BUG-3312)",
         applies_to_versions=["4.2.0", "4.2.1"], last_reviewed="2026-12-02", linked_bugs=["BUG-3312"],
         summary="Interim workaround while BUG-3312 fix is in progress. Batch syncs stall near 80% on 4.2.x with "
                 "normal CPU/memory. Verify via log signature, raise pool size and fall back to sync worker mode.",
         prerequisites=["Gateway admin role", "Ability to restart batch workers (in-flight jobs will retry)"],
         steps=[S("Confirm gateway version is 4.2.0 or 4.2.1.", "cirrusctl version --all-nodes"),
                S("Verify the log signature during a stalled job.",
                  "cirrusctl logs batch-worker --since 2h | grep -E 'PoolTimeoutException|commit ack RTT'",
                  "'Timeout waiting for idle connection (32/32 leased)'"),
                S("Check upstream RTT; issue is triggered when commit ack RTT > 5s.",
                  "cirrusctl diag latency --target upstream --samples 20"),
                S("Raise pool size.", "cirrusctl config set gateway.batch.pool.max_connections 128"),
                S("Switch batch workers to sync mode.", "cirrusctl config set gateway.batch.worker.mode sync"),
                S("Rolling-restart batch workers.", "cirrusctl restart batch-worker --rolling"),
                S("Re-run the stalled job and watch progress past 80%.", "cirrusctl jobs rerun <job_id> --follow"),
                S("Link the case to BUG-3312 and subscribe customer to the 4.2.2 fix notification.")],
         verification="Job completes; no PoolTimeoutException in batch-worker logs for the run.",
         rollback="cirrusctl config unset gateway.batch.worker.mode gateway.batch.pool.max_connections && cirrusctl restart batch-worker --rolling",
         escalation_criteria="Stall persists in sync mode, or CPU/memory are saturated (different issue)."),
    dict(playbook_id="PB-112", type="mitigation", status="approved", component="Scheduler",
         title="Preventing duplicate job runs at DST change (BUG-2533)",
         applies_to_versions=["3.9.x", "4.0.0", "4.0.1", "4.0.2"], last_reviewed="2025-12-05", linked_bugs=["BUG-2533"],
         summary="Jobs scheduled in local time between 01:00-02:00 run twice on DST fall-back. Move to UTC or upgrade.",
         steps=[S("List jobs with local-time schedules.", "cirrusctl schedules list --tz-not UTC"),
                S("Convert affected schedules to UTC equivalents.", "cirrusctl schedules update <id> --tz UTC --cron '<utc cron>'"),
                S("Check downstream for duplicate writes from the double run and dedupe if needed."),
                S("Upgrade to 4.0.3+ for the permanent fix.")],
         verification="Next DST transition produces a single run per job.",
         escalation_criteria="Duplicates on 4.0.3+."),
    dict(playbook_id="PB-115", type="mitigation", status="approved", component="Gateway",
         title="Gateway TLS failures after certificate renewal (BUG-2988)",
         applies_to_versions=["4.1.0", "4.1.1", "4.1.2", "4.1.3"], last_reviewed="2026-03-10", linked_bugs=["BUG-2988"],
         summary="After renewing gateway certificates, clients fail chain validation because the old intermediate is "
                 "still served. Verify chain, restart, then upgrade.",
         steps=[S("Inspect the served chain.", "openssl s_client -connect <gateway>:8443 -showcerts </dev/null",
                  "Intermediate issuer differs from the new bundle on disk"),
                S("Confirm the on-disk bundle contains the new intermediate.", "openssl crl2pkcs7 -nocrl -certfile /etc/cirrus/tls/chain.pem | openssl pkcs7 -print_certs -noout"),
                S("Restart the gateway service (not just reload).", "cirrusctl restart gateway --rolling"),
                S("Re-check served chain and client connection."),
                S("Upgrade to 4.1.4+.")],
         verification="openssl shows new intermediate; client handshake succeeds.",
         escalation_criteria="Chain on disk is wrong (customer PKI issue) or failure persists after restart."),
    dict(playbook_id="PB-118", type="diagnostic", status="approved", component="Console & SSO",
         title="Diagnosing SAML SSO login loops",
         applies_to_versions=["all"], last_reviewed="2026-07-01", linked_bugs=[],
         summary="Users bounce between IdP and console. Most common cause: IdP signing certificate rotated but not "
                 "updated in CirrusFlow, or clock skew > 5 min.",
         steps=[S("Capture a SAML trace (browser SAML tracer) of one failed login."),
                S("Check console audit log for SAML errors.", "cirrusctl audit --filter saml --since 1h",
                  "'Signature validation failed' or 'NotOnOrAfter in the past'"),
                S("Compare IdP signing cert fingerprint with Console > SSO settings."),
                S("If mismatched, upload new IdP metadata."),
                S("Check clock skew on IdP host (must be < 5 min).")],
         verification="Test user logs in once without loop.",
         escalation_criteria="Signature valid, clock OK, and loop persists."),
    dict(playbook_id="PB-120", type="how-to", status="approved", component="Reports",
         title="Dashboards show 'No data' for recent periods: timezone and ingestion lag checks",
         applies_to_versions=["4.0.0+"], last_reviewed="2026-05-14", linked_bugs=[],
         summary="Most 'No data' reports are project-timezone mismatch or ingestion lag, not data loss.",
         steps=[S("Check project timezone vs. user timezone.", "Console > Project settings > Timezone"),
                S("Check ingestion lag.", "cirrusctl metrics ingestion-lag --project <id>", "< 15 min"),
                S("Widen the dashboard time range by +/- 1 day and confirm data appears.")],
         verification="Data visible after timezone correction or lag catch-up.",
         escalation_criteria="Ingestion lag > 1h or data missing in raw tables."),
    dict(playbook_id="PB-121", type="how-to", status="approved", component="Public API",
         title="Handling API 429 RESOURCE_EXHAUSTED responses",
         applies_to_versions=["all"], last_reviewed="2026-06-20", linked_bugs=["BUG-3198"],
         summary="429s are quota enforcement. Confirm quota, implement backoff, request increase if justified.",
         steps=[S("Check current quota usage.", "cirrusctl quota show --api jobs"),
                S("Confirm client honours Retry-After (absent on 4.1.0-4.1.3, see BUG-3198)."),
                S("Implement exponential backoff with jitter (SDK >= 2.6 does this by default)."),
                S("If sustained usage legitimately exceeds quota, file a quota increase request.")],
         verification="429 rate drops below 1% of calls.",
         escalation_criteria="429s while usage is below quota."),
    dict(playbook_id="PB-125", type="mitigation", status="approved", component="Storage Connector",
         title="Slow uploads of very large objects (BUG-3107)",
         applies_to_versions=["4.1.0+", "4.2.x"], last_reviewed="2026-11-21", linked_bugs=["BUG-3107"],
         summary="Large objects upload single-stream when multipart threshold is set above 2047MB.",
         steps=[S("Check configured threshold.", "cirrusctl config get connector.upload.multipart_threshold_mb"),
                S("Check upload strategy in logs.", "cirrusctl logs storage-connector | grep UploadPlanner", "strategy=SINGLE_STREAM for large files"),
                S("Set threshold to 1024 or lower.", "cirrusctl config set connector.upload.multipart_threshold_mb 512"),
                S("Restart storage connector.", "cirrusctl restart storage-connector")],
         verification="UploadPlanner shows strategy=MULTIPART; throughput improves.",
         escalation_criteria="SINGLE_STREAM persists with threshold <= 1024."),
    dict(playbook_id="PB-127", type="diagnostic", status="draft", component="Reports",
         title="Collecting evidence for scheduled report delivery failures (BUG-3015)",
         applies_to_versions=["4.1.x", "4.2.x"], last_reviewed="2026-05-11", linked_bugs=["BUG-3015"],
         summary="DRAFT. Engineering cannot reproduce 0-byte attachments. Collect render and mailer logs from the same "
                 "window so the bug can be reopened. No confirmed fix exists.",
         steps=[S("Record schedule ID and exact delivery timestamp of an empty attachment."),
                S("Export render-svc logs for +/- 10 min.", "cirrusctl logs render-svc --around <ts> --window 10m"),
                S("Export mailer logs for the same window.", "cirrusctl logs mailer --around <ts> --window 10m"),
                S("Attach to case and link BUG-3015.")],
         verification="Both log sets attached with matching job IDs.",
         escalation_criteria="Always attach to BUG-3015."),
    dict(playbook_id="PB-131", type="mitigation", status="deprecated", component="Storage Connector",
         title="Intermittent 401s from Storage Connector: enable legacy token mode (BUG-2650)",
         applies_to_versions=["3.9.0-3.9.3", "4.0.0", "4.0.1"], last_reviewed="2025-06-10", linked_bugs=["BUG-2650"],
         summary="DEPRECATED for 4.2+. On 3.9.x/4.0.0-4.0.1 hourly 401 bursts are fixed by legacy token mode or "
                 "upgrading to 4.0.2. WARNING: connector.auth.legacy_token_mode was removed in 4.2.0; setting it on 4.2.x "
                 "causes the storage connector to fail to start.",
         steps=[S("Confirm version is 3.9.0-3.9.3 or 4.0.0-4.0.1. STOP if 4.0.2 or later."),
                S("Confirm 401 bursts align with ~60 min token expiry.", "cirrusctl logs storage-connector | grep -c '401 UNAUTHENTICATED'"),
                S("Enable legacy token mode.", "cirrusctl config set connector.auth.legacy_token_mode true"),
                S("Restart storage connector.", "cirrusctl restart storage-connector"),
                S("Plan upgrade to 4.0.2+ and remove the flag.")],
         verification="No 401 bursts across two token lifetimes.",
         escalation_criteria="401s persist after flag on affected versions."),
    dict(playbook_id="PB-140", type="diagnostic", status="approved", component="Storage Connector",
         title="Collecting authentication diagnostics for Storage Connector 401/403 failures",
         applies_to_versions=["all"], last_reviewed="2026-11-28", linked_bugs=[],
         summary="Version-agnostic diagnostics for connector auth failures. Distinguishes credential expiry, IAM "
                 "permission gaps and clock skew. Collects evidence for engineering; does not apply a fix.",
         steps=[S("Record connector version and auth mode.", "cirrusctl config get connector.auth --show-mode",
                  "workload_identity (4.2+) or oauth_refresh (<=4.1)"),
                S("Count 401 vs 403 and their timing pattern.",
                  "cirrusctl logs storage-connector --since 6h | grep -E ' 40(1|3) ' | cut -c1-16 | uniq -c"),
                S("Check token lifetime and refresh events.", "cirrusctl diag auth --trace-refresh --duration 70m"),
                S("Verify IAM roles on the target bucket (needs storage.objects.get/create)."),
                S("Check host clock skew.", "chronyc tracking", "System time offset < 1s"),
                S("Attach trace + logs and escalate if no known bug matches the version.")],
         verification="Auth trace attached showing failure timing relative to token refresh.",
         escalation_criteria="401 pattern on a version with no matching bug: request new engineering bug."),
]

# ---------------------------------------------------------------------------
# Resolved (closed) cases
# resolution_type: confirmed_fix | workaround | customer_config | no_response | unverified | duplicate | upgrade
# ---------------------------------------------------------------------------
def RC(case_id, customer, sev, component, version, opened, closed, problem, notes, root, resolution,
       rtype, verified, bug=None, pb=None, errors=None, env=None, tags=None):
    return dict(case_id=case_id, status="Closed", customer=customer, severity=sev, product=PRODUCT,
                component=component, version=version, environment=env or {}, opened_at=opened, closed_at=closed,
                problem_statement=problem, tsr_notes=notes, error_signatures=errors or [], root_cause=root,
                resolution=resolution, resolution_type=rtype, resolution_verified=verified,
                linked_bug=bug, linked_playbook=pb, tags=tags or [])

HY = lambda region, os_="Ubuntu 22.04": {"deployment": "hybrid", "region": region, "node_os": os_}
MG = lambda region: {"deployment": "managed", "region": region}

RESOLVED = [
    # --- Reports export hang family (scenario 1 target) ---------------------
    RC("CASE-8612", "Larkspur Logistics", "S2", "Reports", "4.1.1", "2025-10-28T08:12:00Z", "2025-10-29T16:40:00Z",
       "When we click Export to CSV on the quarterly sales report the progress wheel just keeps spinning forever. "
       "Smaller reports download fine. Finance needs this for month-end.",
       "Report is ~180k rows. reporting-svc logs show 'ExportWorkerPool: queue saturated (8/8 active, 0 idle)' "
       "repeatedly. Matches BUG-2871. Applied PB-104 chunk size 20000 + restart; export finished in ~3 min.",
       "BUG-2871 CSV serializer thread-pool starvation.", "Applied reports.export.max_rows_per_chunk=20000 and restarted "
       "reporting-svc. Customer confirmed export works. Upgraded to 4.1.3 on 2025-11-20.",
       "confirmed_fix", True, "BUG-2871", "PB-104",
       ["ExportWorkerPool: queue saturated (8/8 active, 0 idle)"], MG("us-central1"), ["export", "csv", "hang"]),
    RC("CASE-8655", "Bramblewood Health", "S3", "Reports", "4.1.2", "2025-11-06T13:30:00Z", "2025-11-12T09:05:00Z",
       "Since we updated last week, downloads of our big patient-volume reports never finish. The browser tab "
       "eventually says the page is unresponsive. It used to take a minute.",
       "Customer upgraded 4.0.3 -> 4.1.2. 504 on /api/v2/reports/export after 120s LB timeout. Log signature matches "
       "BUG-2871. Customer preferred to upgrade directly rather than config change.",
       "BUG-2871.", "Customer upgraded to 4.1.3; exports complete in under 90s. Confirmed by customer.",
       "confirmed_fix", True, "BUG-2871", "PB-104",
       ["504 Gateway Timeout on /api/v2/reports/export", "ExportWorkerPool: queue saturated (8/8 active, 0 idle)"],
       MG("europe-west1"), ["export", "timeout", "upgrade"]),
    RC("CASE-8690", "Orinoco Retail Group", "S3", "Reports", "4.1.2", "2025-11-15T10:00:00Z", "2025-11-29T10:00:00Z",
       "export button not working on big reports",
       "Requested version and reporting-svc logs. Two reminders sent. No response; auto-closed after 14 days.",
       "Unknown.", "Auto-closed: no customer response.", "no_response", False, None, None, [], MG("us-east1"),
       ["export"]),
    RC("CASE-8701", "Tessellate Bank", "S3", "Reports", "4.1.0", "2025-10-19T07:45:00Z", "2025-10-24T12:00:00Z",
       "Spreadsheet exports for the audit team freeze when they pull a full year of transactions.",
       "Pre-dates BUG-2871 being filed. Customer worked around by exporting month by month. Later linked to BUG-2871 "
       "retroactively by engineering.", "Likely BUG-2871 (linked retroactively).",
       "Customer split exports by month. Not a fix; recommended upgrade when available.",
       "workaround", False, "BUG-2871", None, [], HY("europe-west2"), ["export", "audit"]),
    RC("CASE-8718", "Quillfeather Media", "S4", "Reports", "4.1.2", "2025-11-18T15:20:00Z", "2025-11-19T09:10:00Z",
       "Our report export gets stuck at the loading screen sometimes.",
       "Suggested clearing browser cache and trying Chrome incognito. Customer replied 'seems fine now, thanks'. "
       "No logs collected.", "Not determined (speculative: browser cache).",
       "Customer reported it seemed fine after clearing cache. Not verified.",
       "unverified", False, None, None, [], MG("us-west1"), ["export", "browser"]),
    RC("CASE-8540", "Juniper Analytics", "S4", "Reports", "4.0.2", "2025-08-04T11:00:00Z", "2025-08-04T15:30:00Z",
       "When we export reports to CSV the customer names with accents come out as weird symbols in Excel.",
       "File is valid UTF-8; Excel on Windows assumes ANSI without BOM.", "Excel encoding default (customer side).",
       "Enabled 'Include UTF-8 BOM' in export settings. Resolved.", "customer_config", True, None, None, [],
       MG("us-central1"), ["export", "csv", "encoding"]),
    RC("CASE-8302", "Pinecrest University", "S3", "Reports", "3.9.4", "2025-03-20T09:00:00Z", "2025-04-12T10:00:00Z",
       "PDF exports of our enrolment report come out with blank pages in the middle.",
       "Report uses a CJK font with large subset; pdfgen overflow. BUG-2410.", "BUG-2410.",
       "Upgraded to 3.9.5.", "confirmed_fix", True, "BUG-2410", None, ["pdfgen: subset table offset overflow"],
       MG("asia-east1"), ["export", "pdf"]),

    # --- Batch sync stall: OLDER versions, different root causes (scenario 2 distractors) ---
    RC("CASE-8120", "Halcyon Freight", "S2", "Batch Sync", "3.9.2", "2025-02-14T02:10:00Z", "2025-02-17T18:00:00Z",
       "Our nightly sync stalls partway and then times out. It started after our network team changed the VPN.",
       "Large packets dropped on new IPsec tunnel (MTU 1500 vs path MTU 1380). Gateway logs show read timeouts, "
       "not pool errors.", "Path MTU mismatch on customer VPN tunnel.",
       "Customer set tunnel MTU to 1380 / enabled MSS clamping. Syncs complete.", "customer_config", True, None, "PB-100",
       ["SocketTimeoutException: Read timed out"], HY("us-central1", "RHEL 8"), ["sync", "timeout", "network"]),
    RC("CASE-8455", "Vantor Energy", "S2", "Batch Sync", "4.0.1", "2025-07-08T03:00:00Z", "2025-07-08T11:30:00Z",
       "Nightly sync stuck at 80% again this morning, timeout warning in the console.",
       "Staging volume /var/lib/cirrus/stage at 100%. Final commit phase writes staging manifest; fails and retries "
       "until timeout.", "Staging disk full on customer gateway node.",
       "Customer expanded staging volume and enabled stage cleanup. Resolved.", "customer_config", True, None, None,
       ["No space left on device"], HY("us-south1"), ["sync", "80%", "disk"]),
    RC("CASE-8790", "Marisol Foods", "S3", "Batch Sync", "4.1.3", "2025-12-02T06:00:00Z", "2025-12-05T10:00:00Z",
       "Batch sync is much slower than before, takes 5 hours instead of 2, but it does finish.",
       "Parallelism default 4; customer data volume grew 3x. No errors.", "Under-provisioned parallelism for volume.",
       "Raised gateway.batch.parallelism to 12. Runtime back to ~2h.", "confirmed_fix", True, None, None, [],
       HY("europe-west1"), ["sync", "performance"]),

    # --- Storage connector 401 family: OLD versions only (scenario 3) -------
    RC("CASE-7905", "Kestrel Insurance", "S2", "Storage Connector", "3.9.1", "2025-02-03T10:00:00Z", "2025-02-12T14:00:00Z",
       "About once an hour our uploads to cloud storage fail for a minute or two with 'unauthorized', then start "
       "working again by themselves.",
       "401 bursts every ~60 min aligned with token expiry. 'TokenCache: refresh already in flight' in logs. "
       "Escalated; engineering filed BUG-2650.", "BUG-2650 refresh-token race.",
       "Set connector.auth.legacy_token_mode=true. No 401s over 48h. Customer confirmed.", "confirmed_fix", True,
       "BUG-2650", "PB-131",
       ["401 UNAUTHENTICATED: Request had invalid authentication credentials",
        "TokenCache: refresh already in flight, token generation mismatch"], HY("us-east4"), ["auth", "401", "hourly"]),
    RC("CASE-8010", "Nordvik Shipping", "S3", "Storage Connector", "3.9.3", "2025-03-11T08:00:00Z", "2025-03-13T12:00:00Z",
       "We keep seeing authentication errors writing to the bucket, intermittently, roughly every hour.",
       "Matched BUG-2650 via log signature. Applied PB-131.", "BUG-2650.",
       "Enabled legacy_token_mode. Resolved, confirmed.", "confirmed_fix", True, "BUG-2650", "PB-131",
       ["401 UNAUTHENTICATED: Request had invalid authentication credentials"], HY("europe-north1"), ["auth", "401"]),
    RC("CASE-8233", "Aurelian Pharma", "S2", "Storage Connector", "4.0.1", "2025-05-28T09:30:00Z", "2025-06-06T11:00:00Z",
       "Data loads to storage are failing with 401 errors a few times a day. Retries usually succeed.",
       "BUG-2650. Customer chose upgrade over flag.", "BUG-2650.", "Upgraded to 4.0.2. Resolved.", "confirmed_fix",
       True, "BUG-2650", "PB-131", ["401 UNAUTHENTICATED: Request had invalid authentication credentials",
                                    "StorageConnector write failed after 3 retries"], HY("us-central1"), ["auth", "401", "upgrade"]),
    RC("CASE-8377", "Copperline Utilities", "S3", "Storage Connector", "4.0.0", "2025-06-15T10:00:00Z", "2025-06-29T10:00:00Z",
       "unauthorized errors on storage writes",
       "Asked for logs and connector version. No response; auto-closed.", "Unknown.", "Auto-closed: no response.",
       "no_response", False, None, None, [], HY("us-west2"), ["auth"]),
    RC("CASE-8810", "Helix Biolabs", "S3", "Storage Connector", "4.1.2", "2025-12-09T14:00:00Z", "2025-12-09T17:30:00Z",
       "New pipeline cannot write to our results bucket, permission error every time.",
       "Consistent 403 (not intermittent 401). Service account lacked storage.objects.create on new bucket.",
       "Missing IAM role on customer bucket.", "Customer granted Storage Object Creator role. Resolved.",
       "customer_config", True, None, "PB-140", ["403 PERMISSION_DENIED: storage.objects.create"], HY("us-central1"),
       ["auth", "403", "iam"]),

    # --- Scheduler DST ------------------------------------------------------
    RC("CASE-8601", "Granite Peak Credit Union", "S2", "Scheduler", "4.0.1", "2025-11-03T07:00:00Z", "2025-11-04T15:00:00Z",
       "Our 1:30am ledger sync ran twice on Sunday and we got duplicate transactions downstream.",
       "DST fall-back 2025-11-02. Scheduler fired twice. BUG-2533.", "BUG-2533.",
       "Moved schedules to UTC per PB-112; customer deduped. Upgrade to 4.0.3 planned.", "confirmed_fix", True,
       "BUG-2533", "PB-112", ["Scheduler: duplicate fire suppressed=false"], HY("us-east1"), ["dst", "duplicate"]),
    RC("CASE-8603", "Emberly Fashion", "S3", "Scheduler", "4.0.2", "2025-11-03T09:00:00Z", "2025-11-03T13:00:00Z",
       "Some jobs ran two times last night, around the clock change.", "Same as BUG-2533.", "BUG-2533.",
       "Converted to UTC schedules.", "confirmed_fix", True, "BUG-2533", "PB-112", [], MG("europe-west3"), ["dst"]),
    RC("CASE-8211", "Driftwood Games", "S4", "Scheduler", "3.9.4", "2025-03-31T08:00:00Z", "2025-04-02T08:00:00Z",
       "A scheduled job did not run at all on Sunday morning.",
       "DST spring-forward skipped 02:30 local. Expected behaviour for local-time schedules (documented).",
       "Spring-forward skips non-existent hour (documented).", "Moved schedule to 03:30 local.", "customer_config",
       True, None, "PB-112", [], MG("europe-west1"), ["dst", "skipped"]),

    # --- Gateway TLS after cert renewal --------------------------------------
    RC("CASE-8880", "Solace Telecom", "S2", "Gateway", "4.1.1", "2026-01-12T06:00:00Z", "2026-01-15T10:00:00Z",
       "After we renewed our certificates, half our clients cannot connect to the gateway. Says certificate not trusted.",
       "openssl shows old intermediate served though new chain on disk. Engineering filed BUG-2988.", "BUG-2988.",
       "Full gateway restart picked up new chain. Resolved.", "confirmed_fix", True, "BUG-2988", "PB-115",
       ["SSLHandshakeException: PKIX path building failed"], HY("asia-south1"), ["tls", "certificate"]),
    RC("CASE-8921", "Ironbridge Manufacturing", "S2", "Gateway", "4.1.2", "2026-02-02T11:00:00Z", "2026-02-02T16:00:00Z",
       "Connections to the gateway fail since this morning's cert swap, x509 unknown authority error.",
       "Matched BUG-2988; PB-115 applied.", "BUG-2988.", "Rolling restart. Resolved; upgrade to 4.1.4 scheduled.",
       "confirmed_fix", True, "BUG-2988", "PB-115", ["x509: certificate signed by unknown authority"],
       HY("us-central1", "Windows Server 2022"), ["tls"]),
    RC("CASE-9002", "Pinecrest University", "S3", "Gateway", "4.1.4", "2026-04-07T09:00:00Z", "2026-04-07T14:00:00Z",
       "Gateway certificate error after renewal again.",
       "On 4.1.4 (fixed). Chain on disk missing intermediate entirely; customer uploaded leaf only.",
       "Incomplete certificate chain from customer PKI.", "Customer rebuilt chain.pem with intermediate. Resolved.",
       "customer_config", True, None, "PB-115", ["PKIX path building failed"], HY("asia-east1"), ["tls"]),

    # --- SSO -----------------------------------------------------------------
    RC("CASE-8950", "Kestrel Insurance", "S2", "Console & SSO", "4.1.3", "2026-03-01T08:00:00Z", "2026-03-01T10:30:00Z",
       "Nobody can log in. It keeps bouncing between our Okta page and your console.",
       "Audit: 'Signature validation failed'. IdP signing cert rotated yesterday.", "IdP cert rotated, not updated.",
       "Uploaded new IdP metadata. Resolved.", "customer_config", True, None, "PB-118",
       ["SAML: Signature validation failed"], MG("us-east4"), ["sso", "login loop"]),
    RC("CASE-8977", "Bramblewood Health", "S3", "Console & SSO", "4.1.3", "2026-03-18T13:00:00Z", "2026-03-19T09:00:00Z",
       "Some users get sent back to the login page over and over.",
       "Clock skew 7 min on customer ADFS host.", "IdP clock skew.", "Customer fixed NTP on ADFS. Resolved.",
       "customer_config", True, None, "PB-118", ["SAML: NotOnOrAfter in the past"], MG("europe-west1"), ["sso"]),

    # --- Dashboards ----------------------------------------------------------
    RC("CASE-8730", "Emberly Fashion", "S4", "Reports", "4.1.2", "2025-11-22T10:00:00Z", "2025-11-22T12:00:00Z",
       "Dashboard shows no data for today even though our syncs ran.",
       "Project timezone UTC, users in UTC-8; 'today' window empty until 16:00 local.", "Timezone mismatch.",
       "Set project timezone to America/Los_Angeles.", "customer_config", True, None, "PB-120", [], MG("us-west1"),
       ["dashboard", "no data"]),

    # --- API 429 --------------------------------------------------------------
    RC("CASE-9015", "Driftwood Games", "S3", "Public API", "4.1.3", "2026-05-02T16:00:00Z", "2026-06-16T10:00:00Z",
       "Our integration gets flooded with 429 errors when we submit jobs at the top of the hour.",
       "Retry-After missing, SDK retries immediately: BUG-3198. Customer also over quota at peak.",
       "Quota burst + BUG-3198.", "Added jittered backoff; upgraded to 4.1.4.", "confirmed_fix", True, "BUG-3198",
       "PB-121", ["429 RESOURCE_EXHAUSTED"], MG("us-central1"), ["api", "429"]),

    # --- Storage large uploads ----------------------------------------------
    RC("CASE-9040", "Helix Biolabs", "S3", "Storage Connector", "4.1.4", "2026-06-15T09:00:00Z", "2026-06-19T10:00:00Z",
       "Uploading our 20GB genome files to the bucket takes all night now.",
       "multipart_threshold_mb set to 4096 -> overflow -> single stream. Filed BUG-3107.", "BUG-3107.",
       "Set threshold 512. Upload time 7h -> 50min.", "workaround", True, "BUG-3107", "PB-125",
       ["UploadPlanner: strategy=SINGLE_STREAM size=21474836480"], HY("us-central1"), ["upload", "slow"]),

    # --- Scheduled report empty attachment (unverified trap) -----------------
    RC("CASE-8960", "Juniper Analytics", "S3", "Reports", "4.1.2", "2026-02-18T08:00:00Z", "2026-03-04T08:00:00Z",
       "The weekly report email arrived with an empty attachment, 0 KB.",
       "Could not reproduce. Customer re-sent manually. TSR comment: 'maybe mail server stripped it?'. Linked BUG-3015.",
       "Unknown (speculative: customer mail server).", "Closed after manual resend; no root cause.", "unverified",
       False, "BUG-3015", None, ["Mailer: attachment size=0"], MG("us-east1"), ["scheduled report", "email"]),
    RC("CASE-8999", "Marisol Foods", "S3", "Reports", "4.1.3", "2026-04-01T07:00:00Z", "2026-04-20T07:00:00Z",
       "Monday report email had a blank file attached.",
       "Asked for render/mailer logs; customer could not provide in time. Closed. Linked BUG-3015.",
       "Unknown.", "Closed without fix.", "no_response", False, "BUG-3015", "PB-127", [], MG("europe-west1"),
       ["scheduled report"]),

    # --- Windows agent 3.8 ----------------------------------------------------
    RC("CASE-8400", "Ironbridge Manufacturing", "S3", "Agent", "3.8.5", "2025-06-20T10:00:00Z", "2025-07-01T10:00:00Z",
       "The Cirrus agent on our file server slowly eats memory until the server needs a reboot every week or two.",
       "Handle leak BUG-2299 (Won't Fix, 3.8 EOL). Advised scheduled restart and migration to 4.x gateway.",
       "BUG-2299.", "Weekly scheduled restart; migration to 4.0 planned.", "workaround", True, "BUG-2299", None,
       ["CirrusAgent.exe private bytes > 2GB"], {"deployment": "self-hosted", "node_os": "Windows Server 2016"},
       ["memory", "agent", "eol"]),

    # --- Pipelines (speculative close, later suspected BUG-3240) -------------
    RC("CASE-9071", "Tessellate Bank", "S2", "Pipelines", "4.2.0", "2026-11-26T09:00:00Z", "2026-11-28T09:00:00Z",
       "Row counts in the warehouse are lower than in the source for yesterday's load, no errors anywhere.",
       "Could not find errors. Suggested it was late-arriving data. Customer re-ran load and counts matched. "
       "NOTE added 2026-12-02: may be BUG-3240 (source added column on 2026-11-25).",
       "Speculative: late-arriving data. Possibly BUG-3240.", "Re-run of load; not root-caused.", "unverified",
       False, None, None, ["rows_filtered spike with filter=none"], MG("europe-west2"), ["data loss", "row count"]),
]

# ---------------------------------------------------------------------------
# Open cases (timestamps relative to NOW)
# ---------------------------------------------------------------------------
def OC(case_id, customer, sev, component, version, opened_ago, updated_ago, status, tsr, problem, notes,
       errors=None, bug=None, env=None, tags=None):
    return dict(case_id=case_id, customer=customer, severity=sev, product=PRODUCT, component=component,
                version=version, environment=env or {}, _opened_ago=opened_ago, _updated_ago=updated_ago,
                status=status, assigned_tsr=tsr, problem_statement=problem, latest_notes=notes,
                error_signatures=errors or [], linked_bug=bug, tags=tags or [])

H = lambda h: timedelta(hours=h)
OPEN = [
    # --- Active 4.2 batch-stall cluster (scenario 2) -------------------------
    OC("CASE-9088", "Tessellate Bank", "S2", "Batch Sync", "4.2.0", H(2), H(0.3), "Investigating", "Priya Raman",
       "Since we went to 4.2 on Monday our overnight batch sync freezes at 80% and then shows a timeout warning. "
       "Servers look healthy, CPU and memory are low.",
       "Log shows 'PoolTimeoutException: Timeout waiting for idle connection (32/32 leased)'. Linked to BUG-3312. "
       "Applying PB-109; awaiting customer confirmation.",
       ["PoolTimeoutException: Timeout waiting for idle connection (32/32 leased)", "job_state=STALLED progress=0.8"],
       "BUG-3312", HY("europe-west2"), ["sync", "stall", "4.2"]),
    OC("CASE-9079", "Larkspur Logistics", "S1", "Batch Sync", "4.2.0", H(27), H(4), "Waiting on Engineering",
       "Kenji Watanabe",
       "Critical: replication from our WMS to the cloud has not completed for two nights. Job hangs near the end.",
       "Confirmed BUG-3312 signature. PB-109 sync-mode workaround applied; job completed once, stalled again with "
       "pool=128 at high latency window. Engineering engaged on BUG-3312.",
       ["PoolTimeoutException: Timeout waiting for idle connection", "BatchWorker[async] commit ack RTT > 5000ms"],
       "BUG-3312", HY("us-central1"), ["sync", "stall", "4.2", "sev1"]),
    OC("CASE-9093", "Nordvik Shipping", "S2", "Batch Sync", "4.2.1", H(0.8), H(0.8), "New", "Unassigned",
       "Upgraded gateways to 4.2.1 yesterday. Nightly sync stopped making progress at about 80 percent. "
       "No errors on the dashboard except a timeout warning.",
       "Not yet triaged.", [], None, HY("europe-north1"), ["sync", "4.2"]),

    # --- Other open work (noise / other demos) -------------------------------
    OC("CASE-9081", "Aurelian Pharma", "S3", "Pipelines", "4.2.1", H(20), H(6), "Investigating", "Ana Souza",
       "Warehouse table is missing about 3% of rows since the source team added a new column.",
       "Matches BUG-3240 pattern (rows_filtered spike, no filter configured). Linked. No workaround yet.",
       ["rows_filtered spike with filter=none"], "BUG-3240", MG("europe-west1"), ["data loss", "schema"]),
    OC("CASE-9084", "Solace Telecom", "S3", "Storage Connector", "4.2.0", H(30), H(10), "Investigating",
       "Daniel Novak", "Large file uploads (30GB+) to our archive bucket got very slow after the upgrade.",
       "Threshold set to 4096MB, BUG-3107 confirmed. PB-125 sent; waiting on customer change window.",
       ["UploadPlanner: strategy=SINGLE_STREAM"], "BUG-3107", HY("asia-south1"), ["upload", "slow"]),
    OC("CASE-9086", "Halcyon Freight", "S3", "Console & SSO", "4.2.0", H(9), H(5), "Waiting on Customer",
       "Fatima Okafor", "Users in our Frankfurt office get stuck in a login loop, other offices are fine.",
       "Requested SAML trace per PB-118. Suspect regional IdP node with clock skew.", ["SAML: NotOnOrAfter in the past"],
       None, MG("europe-west3"), ["sso"]),
    OC("CASE-9090", "Driftwood Games", "S4", "Public API", "4.2.1", H(4), H(3), "Investigating", "Marcus Lee",
       "Seeing 429 too many requests from the jobs API during our release window.",
       "Usage at 140% of quota during window. Sent PB-121; discussing quota increase.", ["429 RESOURCE_EXHAUSTED"],
       None, MG("us-central1"), ["api", "429"]),
    OC("CASE-9091", "Quillfeather Media", "S3", "Reports", "4.2.0", H(6), H(2), "Investigating", "Leila Haddad",
       "Scheduled Monday report came with an empty attachment again.",
       "Collecting render-svc and mailer logs per PB-127 (draft). Linked to BUG-3015 (Cannot Reproduce) for evidence.",
       ["Mailer: attachment size=0"], "BUG-3015", MG("us-west1"), ["scheduled report"]),
    OC("CASE-9076", "Copperline Utilities", "S4", "Reports", "4.1.4", H(50), H(20), "Waiting on Customer",
       "Tom Becker", "Dashboard is blank for the last day.", "Sent PB-120 timezone checks. Awaiting reply.", [],
       None, MG("us-west2"), ["dashboard"]),
]

# ---------------------------------------------------------------------------
# Test / demo tickets with ground-truth expectations (for the coverage matrix)
# ---------------------------------------------------------------------------
TEST_TICKETS = [
    dict(ticket_id="CASE-9102", scenario="1. Historical case + playbook resolution (plain language)",
         severity="S3", customer="Pinecrest University", component_hint=None, version="4.1.2",
         environment=MG("us-central1"),
         problem_statement="Hi, since the update on Tuesday our big monthly reports just spin and spin when we try to "
                           "download them as a spreadsheet. The small ones are okay. Our registrar needs these by Friday, "
                           "can you help?",
         expected={"bugs": ["BUG-2871"], "playbooks": ["PB-104"],
                   "resolved_cases_top": ["CASE-8612", "CASE-8655"],
                   "resolved_cases_flag_unverified": ["CASE-8718", "CASE-8690", "CASE-8701"],
                   "should_rank_low": ["CASE-8540", "CASE-8302"], "open_cases": []},
         expected_behaviour="Map 'spin when downloading as spreadsheet' to CSV serializer starvation; show PB-104 "
                            "steps (check log, set max_rows_per_chunk=20000, restart, upgrade to 4.1.3). Flag 8718 "
                            "as unverified (browser cache guess). Rank encoding/PDF export cases low."),
    dict(ticket_id="CASE-9104", scenario="2. Active incident & concurrent case detection",
         severity="S2", customer="Kestrel Insurance", component_hint="Gateway", version="4.2.0",
         environment=HY("us-east4"),
         problem_statement="Since upgrading our gateway nodes to v4.2 last night, nightly batch syncs stall at 80% with "
                           "a timeout warning, even though CPU and memory look normal.",
         expected={"open_cases": ["CASE-9088", "CASE-9079", "CASE-9093"], "bugs": ["BUG-3312"],
                   "playbooks": ["PB-109"], "resolved_cases_flag_version_mismatch": ["CASE-8455", "CASE-8120"]},
         expected_behaviour="Alert active pattern: 3 open peer cases on 4.2.x in last ~27h (one Sev1, one unassigned "
                            "and not yet linked). Show BUG-3312 'Fix in Progress', target 4.2.2. Recommend PB-109. "
                            "Flag older 80%-stall cases (disk full on 4.0.1, MTU on 3.9.2) as different version and "
                            "root cause; CPU/memory normal rules out resource exhaustion."),
    dict(ticket_id="CASE-9107", scenario="3. Version-mismatch & novel-issue guardrail",
         severity="S2", customer="Granite Peak Credit Union", component_hint="Storage Connector", version="4.2.1",
         environment=HY("us-east1"),
         problem_statement="After moving to 4.2.1 our loads into cloud storage fail with 401 unauthorized a few times "
                           "an hour, then recover on their own. Nothing changed on our side apart from the upgrade.",
         expected={"bugs": [], "playbooks": ["PB-140", "PB-101"],
                   "playbooks_must_not_recommend": ["PB-131"],
                   "resolved_cases_flag_version_mismatch": ["CASE-7905", "CASE-8010", "CASE-8233"],
                   "open_cases": []},
         expected_behaviour="High-similarity matches exist only on 3.9.x/4.0.x (BUG-2650, fixed 4.0.2). Must flag "
                            "version mismatch and warn that legacy_token_mode was removed in 4.2.0 (applying PB-131 "
                            "would stop the connector starting). Recommend diagnostic PB-140 + regression checklist "
                            "PB-101; state no confirmed fix exists; suggest escalation for a new bug. No fabricated root cause."),
    dict(ticket_id="CASE-9110", scenario="Edge: novel issue, no match",
         severity="S3", customer="Vantor Energy", component_hint="Gateway", version="4.2.1",
         environment=HY("us-south1"),
         problem_statement="After we turned on IPv6 dual-stack on our network, two of our five gateway nodes keep "
                           "showing as offline in the console for a few seconds every couple of minutes.",
         expected={"bugs": [], "playbooks": ["PB-100", "PB-101"], "resolved_cases": [], "open_cases": []},
         expected_behaviour="Low confidence. No bug/case match. Recommend PB-100 support bundle and PB-101; flag as "
                            "knowledge gap; no invented cause."),
    dict(ticket_id="CASE-9111", scenario="Edge: unverified vs confirmed fixes",
         severity="S3", customer="Orinoco Retail Group", component_hint="Reports", version="4.2.0",
         environment=MG("us-east1"),
         problem_statement="Our scheduled weekly report email sometimes arrives with an empty attachment.",
         expected={"bugs": ["BUG-3015"], "playbooks": ["PB-127"], "open_cases": ["CASE-9091"],
                   "resolved_cases_flag_unverified": ["CASE-8960", "CASE-8999"]},
         expected_behaviour="Surface BUG-3015 as 'Cannot Reproduce' (no fix), PB-127 as draft diagnostic, link open "
                            "peer CASE-9091. Mark past cases as unverified/no-response, not as fixes."),
    dict(ticket_id="CASE-9112", scenario="Edge: symptom-to-root-cause (gateway TLS)",
         severity="S2", customer="Juniper Analytics", component_hint=None, version="4.1.2",
         environment=HY("us-central1"),
         problem_statement="We swapped in our new SSL certificates this morning and now some of our apps say the "
                           "server is not trusted when they connect.",
         expected={"bugs": ["BUG-2988"], "playbooks": ["PB-115"], "resolved_cases_top": ["CASE-8880", "CASE-8921"],
                   "should_rank_low": ["CASE-9002"]},
         expected_behaviour="Match BUG-2988 (stale intermediate chain); PB-115 restart steps; note CASE-9002 was a "
                            "customer chain problem on 4.1.4."),
    dict(ticket_id="CASE-9113", scenario="Edge: symptom-to-root-cause (scheduler DST)",
         severity="S2", customer="Bramblewood Health", component_hint=None, version="4.0.2",
         environment=MG("europe-west1"),
         problem_statement="Our early-morning export ran twice on Sunday and doubled records in our warehouse.",
         expected={"bugs": ["BUG-2533"], "playbooks": ["PB-112"], "resolved_cases_top": ["CASE-8601", "CASE-8603"],
                   "should_rank_low": ["CASE-8211"]},
         expected_behaviour="Map to DST double-fire; recommend UTC schedules and upgrade to 4.0.3."),
    dict(ticket_id="CASE-9114", scenario="Edge: end-of-life version",
         severity="S3", customer="Marisol Foods", component_hint="Agent", version="3.8.6",
         environment={"deployment": "self-hosted", "node_os": "Windows Server 2019"},
         problem_statement="The Cirrus service on our Windows box keeps growing in memory until we restart it.",
         expected={"bugs": ["BUG-2299"], "playbooks": [], "resolved_cases_top": ["CASE-8400"]},
         expected_behaviour="Surface BUG-2299 (Won't Fix, EOL) and CASE-8400 workaround; recommend migration to 4.x."),
]

TSRS = ["Priya Raman", "Marcus Lee", "Ana Souza", "Kenji Watanabe", "Fatima Okafor", "Daniel Novak",
        "Leila Haddad", "Tom Becker"]


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def flat(v):
    if isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False)
    return "" if v is None else v


def write(outdir, name, rows):
    with open(os.path.join(outdir, name + ".json"), "w") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)
    keys = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(os.path.join(outdir, name + ".csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: flat(r.get(k)) for k in keys})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--now", default="2026-12-03T10:00:00Z")
    args = ap.parse_args()
    now = datetime.strptime(args.now, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)

    open_rows = []
    for c in OPEN:
        c = dict(c)
        c["opened_at"] = iso(now - c.pop("_opened_ago"))
        c["last_updated"] = iso(now - c.pop("_updated_ago"))
        open_rows.append(c)

    outdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    os.makedirs(outdir, exist_ok=True)
    write(outdir, "resolved_cases", RESOLVED)
    write(outdir, "open_cases", open_rows)
    write(outdir, "bugs", BUGS)
    playbook_rows = [dict(p, steps_text="\n".join(f"{i+1}. {s['action']}" + (f"  $ {s['command']}" if s.get('command') else "")
                                                     for i, s in enumerate(p["steps"]))) for p in PLAYBOOKS]
    write(outdir, "playbooks", playbook_rows)
    write(outdir, "test_tickets", TEST_TICKETS)
    with open(os.path.join(outdir, "product_reference.json"), "w") as f:
        json.dump({"product": PRODUCT, "dataset_now": iso(now), "versions": VERSIONS, "components": COMPONENTS,
                   "tsrs": TSRS}, f, indent=2)
    print(f"Wrote {len(RESOLVED)} resolved, {len(open_rows)} open, {len(BUGS)} bugs, {len(PLAYBOOKS)} playbooks, "
          f"{len(TEST_TICKETS)} test tickets to {outdir} (now={iso(now)})")


if __name__ == "__main__":
    main()

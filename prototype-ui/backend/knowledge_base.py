"""Unified Knowledge & Context Layer for Case Intelligence & Precedent Finder.

Contains representative records across all four enterprise support repositories:
1. active_cases  - Live open peer cases for concurrent incident detection
2. known_bugs    - Engineering bug tracker records with status & root causes
3. playbooks     - Official & legacy troubleshooting runbooks
4. past_cases    - Historical resolved & unverified closed cases
"""

from typing import Any, Dict, List

KNOWLEDGE_REPOSITORIES: Dict[str, List[Dict[str, Any]]] = {
    "active_cases": [
        {
            "id": "CASE-9088",
            "title": "Batch sync hanging at 80% post-upgrade to v4.2",
            "status": "Open - Investigating",
            "severity": "Severity 2 (High)",
            "opened_ago": "2 hours ago",
            "assigned_tsr": "Priya Nair (@pnair)",
            "customer_tier": "Enterprise",
            "component": "Gateway",
            "version": "v4.2",
            "symptoms": [
                "batch sync freeze at 80%",
                "GatewayTimeoutException",
                "normal CPU and memory utilization (<35%)",
            ],
            "environment": "Gateway v4.2 upgraded last night; host CPU/RAM < 35%",
            "description": (
                "Customer upgraded gateway nodes to v4.2. Nightly batch jobs freeze at "
                "exactly 80% completion and throw GatewayTimeoutException. Host CPU/RAM "
                "utilization remains under 35%."
            ),
            "linked_bug": "BUG-3312",
            "recommended_playbook": "PB-109",
            "source_url": "crm://cases/CASE-9088",
        },
        {
            "id": "CASE-9101",
            "title": "Intermittent OAuth token refresh failure on v4.2",
            "status": "Open - Triaging",
            "severity": "Severity 2 (High)",
            "opened_ago": "45 minutes ago",
            "assigned_tsr": "Marcus Vance (@mvance)",
            "customer_tier": "Enterprise",
            "component": "Auth-Service",
            "version": "v4.2",
            "symptoms": [
                "HTTP 401 unauthorized",
                "SSO login failures",
                "OAuth token refresh failure",
            ],
            "environment": "Identity provider connector upgraded to v4.2",
            "description": (
                "SSO logins fail intermittently with HTTP 401 after upgrading identity "
                "provider connector to v4.2 during peak token refresh windows."
            ),
            "linked_bug": "BUG-3340",
            "recommended_playbook": "PB-115",
            "source_url": "crm://cases/CASE-9101",
        },
        {
            "id": "CASE-9102",
            "title": "Scheduled PDF/CSV compliance reports timing out on v4.1",
            "status": "Open - Investigating",
            "severity": "Severity 3 (Medium)",
            "opened_ago": "1 hour ago",
            "assigned_tsr": "Elena Rostova (@erostova)",
            "customer_tier": "Mid-Market",
            "component": "Reporting-Engine",
            "version": "v4.1",
            "symptoms": [
                "report export hang",
                "CSV/PDF export timeout",
                "high worker heap usage",
            ],
            "environment": "Reporting-Engine v4.1 with >500k row export datasets",
            "description": (
                "Large scheduled compliance exports hang after 5 minutes when generating "
                "500k+ row CSVs or PDFs on Reporting-Engine v4.1."
            ),
            "linked_bug": None,
            "recommended_playbook": "PB-092",
            "source_url": "crm://cases/CASE-9102",
        },
        {
            "id": "CASE-9103",
            "title": "Gateway v4.2 pods throwing EAI_AGAIN DNS errors after autoscale in eu-west",
            "status": "Open - Escalated to SRE",
            "severity": "Severity 1 (Critical)",
            "opened_ago": "25 minutes ago",
            "assigned_tsr": "Devon Brooks (@dbrooks)",
            "customer_tier": "Enterprise",
            "component": "Gateway",
            "version": "v4.2",
            "symptoms": [
                "EAI_AGAIN DNS resolution failure",
                "pod autoscale upstream drop",
            ],
            "environment": "Gateway v4.2 on Kubernetes eu-west autoscale group",
            "description": (
                "Newly scaled Gateway v4.2 pods in eu-west hit EAI_AGAIN upstream DNS "
                "failures due to CoreDNS conntrack saturation during scale-out."
            ),
            "linked_bug": "BUG-3355",
            "recommended_playbook": "PB-121",
            "source_url": "crm://cases/CASE-9103",
        },
        {
            "id": "CASE-9105",
            "title": "Search-Indexer v5.1 bulk product import SKUs missing from search",
            "status": "Open - Investigating",
            "severity": "Severity 2 (High)",
            "opened_ago": "50 minutes ago",
            "assigned_tsr": "Mei Lin (@mlin)",
            "customer_tier": "Enterprise",
            "component": "Search-Indexer",
            "version": "v5.1",
            "symptoms": [
                "stale search results",
                "bulk API SKUs missing",
            ],
            "environment": "Search-Indexer v5.1 after Bulk API ingestion",
            "description": (
                "Bulk product import returns 200 OK on Search-Indexer v5.1, but index "
                "segment refresh queue lags behind so new SKUs do not appear for hours."
            ),
            "linked_bug": "BUG-3408",
            "recommended_playbook": "PB-130",
            "source_url": "crm://cases/CASE-9105",
        },
    ],
    "known_bugs": [
        {
            "id": "BUG-3312",
            "title": "Connection pool exhaustion in v4.2 async batch worker under high latency",
            "status": "Fix in Progress (Target: v4.2.1)",
            "severity": "P1 - High",
            "component": "Gateway",
            "affected_versions": ["v4.2"],
            "fixed_in_version": "v4.2.1 (Scheduled)",
            "symptoms": [
                "batch stall at 80% payload flush",
                "timeout warning",
                "silent thread starvation",
                "normal CPU and memory",
            ],
            "root_cause": (
                "In v4.2, the async batch worker defaulted max_pool_connections to 16 "
                "without an idle-reclaim timeout, causing silent thread starvation at ~80% "
                "payload flush when downstream latency exceeds 120ms while CPU/memory stay low."
            ),
            "workaround_playbook": "PB-109",
            "source_url": "jira://bugs/BUG-3312",
        },
        {
            "id": "BUG-3340",
            "title": "JWKS cache race condition in Auth-Service v4.2 OAuth refresh flow",
            "status": "Fix in Progress (Target: v4.2.1)",
            "severity": "P2 - High",
            "component": "Auth-Service",
            "affected_versions": ["v4.2"],
            "fixed_in_version": "v4.2.1 (Scheduled)",
            "symptoms": [
                "HTTP 401 on token refresh",
                "intermittent SSO failure",
                "key rotation mismatch",
            ],
            "root_cause": (
                "Concurrent OAuth token refresh requests trigger unsynchronized JWKS cache "
                "eviction in v4.2, briefly rejecting valid refresh tokens with HTTP 401."
            ),
            "workaround_playbook": "PB-115",
            "source_url": "jira://bugs/BUG-3340",
        },
        {
            "id": "BUG-3355",
            "title": "CoreDNS conntrack UDP socket exhaustion on Gateway v4.2 rapid autoscale",
            "status": "Fix in Progress (Target: v4.2.2)",
            "severity": "P1 - High",
            "component": "Gateway",
            "affected_versions": ["v4.2"],
            "fixed_in_version": "v4.2.2 (Scheduled)",
            "symptoms": ["EAI_AGAIN DNS resolution failure", "pod autoscale upstream drop"],
            "root_cause": (
                "Gateway v4.2 opens unpooled UDP DNS lookups on cold pod startup, triggering "
                "EAI_AGAIN under rapid horizontal pod autoscaling."
            ),
            "workaround_playbook": "PB-121",
            "source_url": "jira://bugs/BUG-3355",
        },
        {
            "id": "BUG-3408",
            "title": "Deferred segment commit deadlock in Search-Indexer v5.1 bulk ingestion",
            "status": "Fix in Progress (Target: v5.1.2)",
            "severity": "P2 - High",
            "component": "Search-Indexer",
            "affected_versions": ["v5.1"],
            "fixed_in_version": "v5.1.2 (Scheduled)",
            "symptoms": ["stale search results", "bulk API SKUs missing"],
            "root_cause": (
                "Bulk API commits skip immediate Lucene segment flush when batch size > 10k "
                "in v5.1, delaying visibility of newly indexed SKUs."
            ),
            "workaround_playbook": "PB-130",
            "source_url": "jira://bugs/BUG-3408",
        },
        {
            "id": "BUG-3180",
            "title": "Stale read-replica pointer lock in Cache-Layer v3.8 after DB failover",
            "status": "Verified Workaround Available",
            "severity": "P2 - High",
            "component": "Cache-Layer",
            "affected_versions": ["v3.8"],
            "fixed_in_version": "v3.9",
            "symptoms": ["dashboards spin forever", "never load charts", "database failover"],
            "root_cause": (
                "After primary DB failover, Cache-Layer v3.8 retains pinned stale replica "
                "connections causing widget queries to hang indefinitely while UI spinners loop."
            ),
            "workaround_playbook": "PB-140",
            "source_url": "jira://bugs/BUG-3180",
        },
        {
            "id": "BUG-3095",
            "title": "Silent dead-letter queue overflow in Queue-Broker v2.9 during peak bursts",
            "status": "Resolved in v2.10",
            "severity": "P1 - High",
            "component": "Queue-Broker",
            "affected_versions": ["v2.9"],
            "fixed_in_version": "v2.10",
            "symptoms": ["200 OK then files vanish", "invoices disappear", "peak traffic"],
            "root_cause": (
                "Queue-Broker v2.9 acknowledges ingress with 200 OK before async ring-buffer "
                "overflow drops unpersisted jobs when worker queue depth exceeds 50k."
            ),
            "workaround_playbook": "PB-144",
            "source_url": "jira://bugs/BUG-3095",
        },
        {
            "id": "BUG-3210",
            "title": "Mobile refresh-token sliding window reset defect in Auth-Service v4.1",
            "status": "Resolved in v4.2",
            "severity": "P2 - Medium",
            "component": "Auth-Service",
            "affected_versions": ["v4.1"],
            "fixed_in_version": "v4.2",
            "symptoms": ["logged out every 15 minutes", "remember me ignored", "mobile logout"],
            "root_cause": (
                "Auth-Service v4.1 defaults mobile client session_ttl to access-token 900s "
                "lifetime when offline_access scope is omitted in legacy mobile handshake."
            ),
            "workaround_playbook": "PB-148",
            "source_url": "jira://bugs/BUG-3210",
        },
        {
            "id": "BUG-3260",
            "title": "Single-threaded head-of-line blocking in Webhook-Dispatcher v3.4",
            "status": "Verified Workaround Available",
            "severity": "P2 - High",
            "component": "Webhook-Dispatcher",
            "affected_versions": ["v3.4"],
            "fixed_in_version": "v3.5",
            "symptoms": ["webhooks arrive 40 minutes late", "fraud alerts delayed", "new partner endpoints"],
            "root_cause": (
                "Slow or timing-out partner endpoints stall the shared FIFO delivery shard in "
                "Webhook-Dispatcher v3.4, delaying healthy fraud alert queues by 30-45 minutes."
            ),
            "workaround_playbook": "PB-152",
            "source_url": "jira://bugs/BUG-3260",
        },
        {
            "id": "BUG-2904",
            "title": "Thread-pool starvation & unbounded buffer in CSV export serializer",
            "status": "Resolved in v4.1 (Legacy v4.0)",
            "severity": "P2 - Medium",
            "component": "Reporting-Engine",
            "affected_versions": ["v4.0", "v4.0.2"],
            "fixed_in_version": "v4.1",
            "symptoms": [
                "reports hang on export",
                "CSV export serialization stall",
                "memory spike after update",
            ],
            "root_cause": (
                "Unbounded in-memory row buffer combined with synchronous thread-pool "
                "starvation in the legacy v4.0 CSV serializer."
            ),
            "workaround_playbook": "PB-084",
            "source_url": "jira://bugs/BUG-2904",
        },
        {
            "id": "BUG-2811",
            "title": "JVM G1GC pause stalls during nightly Gateway v4.0 batch flush",
            "status": "Closed - Obsolete Architecture (v4.0 Only)",
            "severity": "P2 - Medium",
            "component": "Gateway",
            "affected_versions": ["v4.0"],
            "fixed_in_version": "v4.1 (Migrated to Go runtime)",
            "symptoms": [
                "nightly batch timeout",
                "slow batch exports",
                "JVM garbage collection pause",
            ],
            "root_cause": (
                "Legacy v4.0 Java-based gateway suffered full-GC stop-the-world pauses "
                "during large batch payload serialization. Gateway v4.2+ runs on Go runtime."
            ),
            "workaround_playbook": "PB-084",
            "source_url": "jira://bugs/BUG-2811",
        },
    ],
    "playbooks": [
        {
            "id": "PB-109",
            "title": "Mitigating v4.2 Batch Worker Pool Exhaustion",
            "approval_status": "Official / Verified",
            "component": "Gateway",
            "applicable_versions": ["v4.2"],
            "summary": (
                "Verified configuration workaround for v4.2 async batch worker connection "
                "pool saturation (BUG-3312) without restarting the entire cluster."
            ),
            "steps": [
                "Verify pool saturation via CLI: `gw-admin metrics --component=batch-worker | grep active_conns` (confirm `active_conns == 16/16`).",
                "Edit `/etc/gateway/worker.yaml` and set `async_pool.max_connections: 64` and `async_pool.idle_timeout_ms: 5000`.",
                "Perform a rolling reload of gateway worker daemons: `systemctl reload gw-batch-worker`.",
                "Re-trigger the failed batch job and monitor progress past the 80% checkpoint.",
            ],
            "source_url": "kb://playbooks/PB-109",
        },
        {
            "id": "PB-115",
            "title": "Auth-Service v4.2 JWKS Cache Pinning Workaround",
            "approval_status": "Official / Verified",
            "component": "Auth-Service",
            "applicable_versions": ["v4.2"],
            "summary": (
                "Prevents transient HTTP 401 SSO failures during OAuth refresh by enabling "
                "sticky JWKS cache TTL in v4.2."
            ),
            "steps": [
                "Inspect auth logs for `jwks_cache_miss` alongside `HTTP 401`: `journalctl -u auth-service -n 200 | grep jwks`.",
                "Set `oauth.jwks_stale_while_revalidate_sec: 300` in `/etc/auth/oidc.yaml`.",
                "Reload Auth-Service: `systemctl reload auth-service`.",
            ],
            "source_url": "kb://playbooks/PB-115",
        },
        {
            "id": "PB-121",
            "title": "Enable NodeLocal DNSCache & TCP DNS Pooling on Gateway v4.2",
            "approval_status": "Official / Verified",
            "component": "Gateway",
            "applicable_versions": ["v4.2"],
            "summary": "Eliminates EAI_AGAIN DNS errors during Kubernetes pod autoscaling (BUG-3355).",
            "steps": [
                "Check DNS error rate: `gw-admin metrics --component=dns | grep EAI_AGAIN`.",
                "Set `dns.resolver_mode: tcp_pooled` and `dns.cache_ttl_sec: 30` in `/etc/gateway/network.yaml`.",
                "Apply rolling restart to scaled Gateway pods: `kubectl rollout restart deploy/gateway-v42`.",
            ],
            "source_url": "kb://playbooks/PB-121",
        },
        {
            "id": "PB-130",
            "title": "Force Near-Real-Time Segment Refresh on Search-Indexer v5.1",
            "approval_status": "Official / Verified",
            "component": "Search-Indexer",
            "applicable_versions": ["v5.1"],
            "summary": "Ensures newly imported bulk SKUs become searchable within 5 seconds (BUG-3408).",
            "steps": [
                "Inspect pending segment queue: `search-cli index status --pending-segments`.",
                "Set `bulk_ingest.auto_refresh_interval_ms: 5000` in `/etc/search/indexer.yaml`.",
                "Trigger immediate flush: `search-cli index refresh --collection=products`.",
            ],
            "source_url": "kb://playbooks/PB-130",
        },
        {
            "id": "PB-140",
            "title": "Flush Stale DB Replica Pointers on Cache-Layer v3.8 After Failover",
            "approval_status": "Official / Verified",
            "component": "Cache-Layer",
            "applicable_versions": ["v3.8"],
            "summary": "Resolves spinning dashboard charts after database failover (BUG-3180).",
            "steps": [
                "Verify hung pool sockets: `cache-cli pool stats --show-stale`.",
                "Reset read-replica connection pool: `cache-cli pool reset --target=read-replicas`.",
                "Enable automatic failover health probe in `/etc/cache/cluster.yaml`: `db_probe_interval_ms: 2000`.",
            ],
            "source_url": "kb://playbooks/PB-140",
        },
        {
            "id": "PB-144",
            "title": "Enable Synchronous WAL Backpressure on Queue-Broker v2.9",
            "approval_status": "Official / Verified",
            "component": "Queue-Broker",
            "applicable_versions": ["v2.9"],
            "summary": "Prevents silent invoice drops during traffic spikes (BUG-3095).",
            "steps": [
                "Inspect dropped message counter: `qb-admin stats --metric=ring_overflow_drops`.",
                "Set `ingress.ack_mode: wal_sync` and `ingress.max_queue_depth: 200000` in `/etc/queue-broker/broker.conf`.",
                "Reload Queue-Broker safely: `systemctl reload queue-broker`.",
            ],
            "source_url": "kb://playbooks/PB-144",
        },
        {
            "id": "PB-148",
            "title": "Preserve Mobile Refresh-Token Sliding TTL on Auth-Service v4.1",
            "approval_status": "Official / Verified",
            "component": "Auth-Service",
            "applicable_versions": ["v4.1"],
            "summary": "Fixes 15-minute mobile session logouts when Remember Me is enabled (BUG-3210).",
            "steps": [
                "Confirm short TTL in token claims: `auth-cli token inspect --client=mobile`.",
                "Set `mobile.enforce_sliding_refresh_ttl_days: 30` in `/etc/auth/sessions.yaml`.",
                "Reload Auth-Service: `systemctl reload auth-service`.",
            ],
            "source_url": "kb://playbooks/PB-148",
        },
        {
            "id": "PB-152",
            "title": "Isolate Slow Partner Endpoints into Dedicated Webhook Delivery Shards",
            "approval_status": "Official / Verified",
            "component": "Webhook-Dispatcher",
            "applicable_versions": ["v3.4"],
            "summary": "Eliminates 30-45 minute fraud alert webhook delays (BUG-3260).",
            "steps": [
                "Identify slow endpoints: `wh-cli queue top-latency --limit=10`.",
                "Enable per-tenant circuit breaker & shard isolation in `/etc/webhooks/dispatcher.yaml`: `delivery.per_endpoint_workers: 8` and `delivery.timeout_ms: 3000`.",
                "Reload Webhook-Dispatcher: `systemctl reload webhook-dispatcher`.",
            ],
            "source_url": "kb://playbooks/PB-152",
        },
        {
            "id": "PB-092",
            "title": "Streaming Mode Enablement for Large Reporting-Engine Exports",
            "approval_status": "Official / Verified",
            "component": "Reporting-Engine",
            "applicable_versions": ["v4.1", "v4.2"],
            "summary": (
                "Switches Reporting-Engine CSV/PDF exports to chunked streaming mode to "
                "eliminate export timeouts on large datasets."
            ),
            "steps": [
                "Check active export queue depth: `rep-cli status --queue=export`.",
                "Enable chunked streaming in `/etc/reporting/export.conf`: `streaming_chunk_rows=10000`.",
                "Restart export worker: `systemctl restart reporting-export-worker`.",
            ],
            "source_url": "kb://playbooks/PB-092",
        },
        {
            "id": "PB-084",
            "title": "Legacy v4.0 Gateway JVM Memory & Export Flush Workaround",
            "approval_status": "Official (Legacy v4.0 Only)",
            "component": "Gateway",
            "applicable_versions": ["v4.0", "v4.0.2"],
            "summary": (
                "Legacy JVM garbage collection tuning for v4.0 Gateway & Reporting nodes. "
                "OBSOLETE on v4.2+ (Gateway runtime migrated from JVM to Go in v4.1)."
            ),
            "steps": [
                "Set `-XX:+UseG1GC -XX:MaxGCPauseMillis=200` in `/etc/gateway/jvm.options` (DO NOT apply to v4.2+ as runtime moved to Go; `/etc/gateway/jvm.options` does not exist on v4.2+)."
            ],
            "source_url": "kb://playbooks/PB-084",
        },
        {
            "id": "PB-061",
            "title": "Legacy v3.9 SAML SHA-1 Fallback & v3.2 Cache Policy (Deprecated)",
            "approval_status": "Deprecated (Security / Legacy Risk)",
            "component": "Auth-Service",
            "applicable_versions": ["v3.9"],
            "summary": (
                "Deprecated v3.9 SAML SHA-1 compatibility flag (`saml.allow_sha1_fallback=true`). "
                "REMOVED and INSECURE on v4.2+."
            ),
            "steps": [
                "DO NOT apply `saml.allow_sha1_fallback=true` on Auth-Service v4.2+; upgrade IdP signing certificate to SHA-256 instead."
            ],
            "source_url": "kb://playbooks/PB-061",
        },
        {
            "id": "PB-001",
            "title": "Baseline Diagnostic Bundle Collection for Novel Issues",
            "approval_status": "Official / General",
            "component": "All",
            "applicable_versions": ["All"],
            "summary": (
                "Standard non-invasive diagnostic capture procedure when no verified bug "
                "or precedent matches the customer's configuration or error signature."
            ),
            "steps": [
                "Run `gw-diag collect --full --since=24h` on affected nodes to capture system, TLS/kernel, and daemon logs.",
                "Capture live runtime stack/thread traces during active failure: `gw-diag trace --duration=30s` (or `kill -3 <pid>` for JVM services).",
                "Record exact OS kernel, FIPS/security mode, and binary build hash: `uname -a && fips-mode-setup --check && gw-admin version --verbose`.",
                "Attach the signed diagnostic archive to an Engineering Escalation ticket before proposing configuration changes.",
            ],
            "source_url": "kb://playbooks/PB-001",
        },
    ],
    "past_cases": [
        {
            "id": "CASE-8840",
            "title": "Gateway batch job stalls at 80% after v4.2 canary rollout",
            "resolution_status": "Confirmed Fix",
            "component": "Gateway",
            "version": "v4.2",
            "symptoms": ["batch job stalls at 80%", "timeout warning", "normal CPU/RAM"],
            "summary": (
                "Customer hit 80% stall on v4.2 canary rollout with normal host CPU/RAM. "
                "Resolved immediately by applying PB-109 pool size increase."
            ),
            "resolution": "Applied PB-109 (`async_pool.max_connections: 64`, `idle_timeout_ms: 5000`). Batch completed in 4 minutes.",
            "steps": [
                "Verified `active_conns == 16/16` via `gw-admin metrics --component=batch-worker`.",
                "Updated `/etc/gateway/worker.yaml` per PB-109 and reloaded `gw-batch-worker`.",
            ],
            "source_url": "crm://cases/CASE-8840",
        },
        {
            "id": "CASE-7412",
            "title": "Nightly batch timeout & slow exports on Gateway v4.0",
            "resolution_status": "Confirmed Fix (Outdated Version)",
            "component": "Gateway",
            "version": "v4.0",
            "symptoms": ["nightly batch timeout", "slow batch exports", "JVM GC pause"],
            "summary": "Batch exports stalled on Gateway v4.0 due to legacy JVM garbage collection pauses.",
            "resolution": "Applied PB-084 JVM G1GC flags (`-XX:+UseG1GC`). WARNING: Obsolete on v4.2+ because Gateway moved off JVM to Go in v4.1.",
            "steps": ["Added `-XX:+UseG1GC` in `/etc/gateway/jvm.options` (v4.0 only — invalid on v4.2+)."],
            "source_url": "crm://cases/CASE-7412",
        },
        {
            "id": "CASE-8102",
            "title": "Gateway sync slowness during maintenance window",
            "resolution_status": "Unverified / Closed - No Customer Response",
            "component": "Gateway",
            "version": "v4.1",
            "symptoms": ["sync slowness", "batch timeout"],
            "summary": (
                "TSR suggested disabling TLS inspection as a guess; customer never replied "
                "before ticket auto-closed after 7 days."
            ),
            "resolution": "Speculative workaround only (unconfirmed; never validated in production).",
            "steps": ["Unverified TSR note: 'Try temporarily bypassing TLS inspection proxy' (NOT recommended)."],
            "source_url": "crm://cases/CASE-8102",
        },
        {
            "id": "CASE-8615",
            "title": "Exports hang indefinitely after yesterday's Reporting-Engine update",
            "resolution_status": "Confirmed Fix",
            "component": "Reporting-Engine",
            "version": "v4.1",
            "symptoms": ["reports hang on export", "export timeout after update"],
            "summary": (
                "Customer reported 'Reports hang on export after yesterday's update'. Root cause "
                "was large dataset buffering resolved by enabling chunked streaming (PB-092)."
            ),
            "resolution": "Enabled `streaming_chunk_rows=10000` per PB-092; scheduled exports succeeded.",
            "steps": ["Enabled chunked streaming mode in `/etc/reporting/export.conf` per PB-092."],
            "source_url": "crm://cases/CASE-8615",
        },
        {
            "id": "CASE-6105",
            "title": "Legacy Cache-Layer v3.2 volatile-ttl eviction tuning",
            "resolution_status": "Confirmed Fix (Outdated Version)",
            "component": "Cache-Layer",
            "version": "v3.2",
            "symptoms": ["evicting session keys early", "maxmemory-policy volatile-ttl"],
            "summary": "Legacy v3.2 Cache-Layer used Redis volatile-ttl policy before v3.8 segmented keyspaces.",
            "resolution": "Applied v3.2 `maxmemory-policy volatile-ttl`. WARNING: Obsolete on v3.8+ segmented keyspace engine.",
            "steps": ["Do NOT apply v3.2 `volatile-ttl` directly to v3.8 without verifying segmented eviction thresholds."],
            "source_url": "crm://cases/CASE-6105",
        },
        {
            "id": "CASE-8720",
            "title": "Dashboard widgets stuck spinning after database failover on Cache-Layer v3.8",
            "resolution_status": "Confirmed Fix",
            "component": "Cache-Layer",
            "version": "v3.8",
            "symptoms": ["dashboards spin forever", "never load charts", "database failover"],
            "summary": "Resolved by resetting stale read-replica pool per PB-140.",
            "resolution": "Ran `cache-cli pool reset --target=read-replicas` and charts loaded immediately.",
            "steps": ["Executed PB-140 replica pool reset."],
            "source_url": "crm://cases/CASE-8720",
        },
    ],
}
